import { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, ImagePlus, ScanLine } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { readBookingPath } from '@/lib/utils/bookingQr';
import { Button } from './ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';

async function decode(source: CanvasImageSource, width: number, height: number) {
    const { default: jsQR } = await import('jsqr');
    const canvas = document.createElement('canvas');
    const scale = Math.min(1, 1200 / Math.max(width, height));
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const ctx = canvas.getContext('2d')!;
    ctx.drawImage(source, 0, 0, canvas.width, canvas.height);
    const frame = ctx.getImageData(0, 0, canvas.width, canvas.height);
    return jsQR(frame.data, frame.width, frame.height)?.data;
}

function Scanner({ onScan }: { onScan: (path: string) => void }) {
    const video = useRef<HTMLVideoElement>(null);
    const [camera, setCamera] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');
    const session = useRef<AbortController>();

    useEffect(() => {
        const run = new AbortController();
        session.current = run;
        if (!camera) return () => run.abort();
        let stream: MediaStream | undefined;
        let timer: number;
        async function start() {
            try {
                stream = await navigator.mediaDevices.getUserMedia({
                    video: { facingMode: { ideal: 'environment' } }, audio: false,
                });
                if (run.signal.aborted || !video.current) {
                    stream.getTracks().forEach(track => track.stop());
                    return;
                }
                video.current.srcObject = stream;
                await video.current.play();
                await scan();
            } catch {
                if (run.signal.aborted) return;
                setCamera(false);
                setError('Camera unavailable. Allow camera access on HTTPS or localhost, or upload an image.');
            }
        }
        async function scan() {
            const el = video.current;
            if (!el || run.signal.aborted) return;
            if (el.readyState >= 2 && !document.hidden) {
                const value = await decode(el, el.videoWidth, el.videoHeight);
                if (run.signal.aborted) return;
                if (value) {
                    const path = readBookingPath(value);
                    if (path) return onScan(path);
                    setError('Use a bike QR code from this BoltBike site.');
                }
            }
            timer = window.setTimeout(() => {
                scan().catch(() => {
                    setError('Couldn’t read the camera. Try uploading the QR image.');
                    setCamera(false);
                });
            }, 350);
        }
        void start();
        return () => {
            run.abort();
            window.clearTimeout(timer);
            stream?.getTracks().forEach(track => track.stop());
        };
    }, [camera, onScan]);

    async function upload(file: File) {
        const run = session.current;
        if (!run) return;
        setLoading(true);
        setError('');
        try {
            const image = await createImageBitmap(file);
            try {
                const value = await decode(image, image.width, image.height);
                if (run.signal.aborted) return;
                const path = value && readBookingPath(value);
                if (path) onScan(path);
                else setError(value ? 'Use a bike QR code from this BoltBike site.' : 'No QR code found. Try a clearer image.');
            } finally {
                image.close();
            }
        } catch {
            setError('Couldn’t read this image. Try a PNG or JPEG.');
        } finally {
            setLoading(false);
        }
    }

    return <>
        {camera && <video className="max-h-72 w-full rounded-lg bg-black" aria-label="QR scanner" muted playsInline ref={video} />}
        <Button type="button" disabled={loading} onClick={() => { setError(''); setCamera(!camera); }}>
            <Camera size={16} />{camera ? 'Stop camera' : 'Use camera'}
        </Button>
        {!camera && <label className="flex cursor-pointer items-center justify-center gap-2 rounded-md border p-3 text-sm font-medium focus-within:ring-2">
            <ImagePlus size={16} />{loading ? 'Reading image…' : 'Upload QR image'}
            <input className="sr-only" type="file" accept="image/*" disabled={loading} onChange={event => {
                const file = event.target.files?.[0];
                event.target.value = '';
                if (file) void upload(file);
            }} />
        </label>}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
    </>;
}

export default function ScanBooking() {
    const [open, setOpen] = useState(false);
    const navigate = useNavigate();
    const openBooking = useCallback((path: string) => {
        setOpen(false);
        navigate(path);
    }, [navigate]);
    return <Dialog open={open} onOpenChange={setOpen}>
        <DialogTrigger asChild><Button variant="outline"><ScanLine size={18} />Scan QR</Button></DialogTrigger>
        <DialogContent className="max-h-[90dvh] overflow-auto sm:max-w-sm">
            <DialogHeader>
                <DialogTitle>Scan a bike QR code</DialogTitle>
                <DialogDescription>Use your camera or select an image to open the booking form.</DialogDescription>
            </DialogHeader>
            {open && <Scanner onScan={openBooking} />}
        </DialogContent>
    </Dialog>;
}
