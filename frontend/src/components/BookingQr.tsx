import { useRef } from 'react';
import { Download, QrCode } from 'lucide-react';
import { QRCodeCanvas } from 'qrcode.react';
import { bookingUrl } from '@/lib/utils/bookingQr';
import type { Bike } from '@/lib/types/bike';
import { Button } from './ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';

export function BookingCode({ bike }: { bike: Bike }) {
    const canvas = useRef<HTMLCanvasElement>(null);
    const url = bookingUrl(bike.id);
    const local = ['localhost', '127.0.0.1', '[::1]'].includes(new URL(url).hostname);
    function download() {
        if (!canvas.current) return;
        const link = document.createElement('a');
        link.href = canvas.current.toDataURL('image/png');
        link.download = 'BoltBike-' + bike.id + '-booking.png';
        link.click();
    }
    return <div className="grid justify-items-center gap-3 text-center">
        <QRCodeCanvas ref={canvas} value={url} size={768} marginSize={4} level="M"
            title={'Book ' + bike.title} style={{ width: 'min(100%, 224px)', height: 'auto' }} />
        <p className="text-sm font-semibold">{bike.title} · #{bike.id}</p>
        <p className="break-all text-xs text-slate-600">{url}</p>
        {local && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
            This link opens on this computer. To test it here, download the image and use Explore Bikes → Scan QR.
            For phone scans, generate the code from a site your phone can reach.
        </p>}
        <Button type="button" variant="outline" onClick={download}><Download size={16} />Download QR code</Button>
    </div>;
}

export function BookingQr({ bike }: { bike: Bike }) {
    return <Dialog>
        <DialogTrigger asChild>
            <Button variant="outline" size="sm"><QrCode size={16} />QR code</Button>
        </DialogTrigger>
        <DialogContent className="max-h-[90dvh] overflow-auto sm:max-w-sm">
            <DialogHeader>
                <DialogTitle>Scan to book</DialogTitle>
                <DialogDescription>Scan with a phone camera to open this bike’s booking page.</DialogDescription>
            </DialogHeader>
            <BookingCode bike={bike} />
        </DialogContent>
    </Dialog>;
}
