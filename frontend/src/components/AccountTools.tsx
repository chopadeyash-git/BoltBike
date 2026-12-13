import { useState } from 'react';
import { usePanel, useAction, privateFile } from '@/hooks/useRentalTools';
import { Bell, ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { apiRequest } from '@/lib/utils/apiRequest';
import { Button } from './ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';

type Photo = {
    id: number; kind: string; user__email: string; status: string; note: string;
    bike_id: number | null; created_at: string;
};
type Account = { bikes: { id: number; title: string }[]; queue: Photo[] };

function PhotoRow({ row, review = false }: { row: Photo; review?: boolean }) {
    const { busy, run } = useAction();
    const path = 'documents/' + row.id + '/';
    const [src, setSrc] = useState('');
    const damage = ['before', 'after'].includes(row.kind);
    return <div className="space-y-2 rounded-lg border bg-white p-3 text-sm">
        <div className="flex flex-wrap justify-between gap-2">
            <strong className="capitalize">{row.kind} {row.bike_id && ' · Bike #' + row.bike_id}</strong>
            {!damage && <span className="capitalize">{row.status}</span>}
        </div>
        <p className="break-all text-xs">{row.user__email} · {new Date(row.created_at).toLocaleString()}</p>
        {row.note && <p className="break-words">{row.note}</p>}
        {src && <img className="max-h-96 w-full object-contain" src={src} alt={row.kind} />}
        <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" disabled={busy} onClick={() => run(async () => {
                if (src) return setSrc('');
                const file = await privateFile(path);
                const reader = new FileReader();
                reader.onload = () => setSrc(String(reader.result));
                reader.readAsDataURL(file);
            })}>{src ? 'Hide photo' : 'View photo'}</Button>
            {review && src && ['verified', 'rejected'].map(status =>
                <Button key={status} size="sm" disabled={busy} variant={status === 'verified' ? 'default' : 'outline'}
                    onClick={() => run(() => apiRequest('/bookings/' + path, { method: 'POST', body: JSON.stringify({ status }) }))}>
                    {status === 'verified' ? 'Verify' : 'Reject'}
                </Button>)}
        </div>
    </div>;
}

export function EvidencePanel({ id, status, account }: { id?: number; status?: string; account?: Account }) {
    const path = id ? id + '/photos/' : 'documents/';
    const photos = usePanel<Photo[]>(path);
    const { run, busy } = useAction();
    const [kind, setKind] = useState(id ? (status === 'completed' ? 'after' : 'before') : 'identity');
    return <div className="space-y-3 text-sm">
        <form className="grid gap-3 rounded-lg bg-slate-50 p-3" onSubmit={event => {
            event.preventDefault();
            const form = event.currentTarget;
            const data = new FormData(form);
            void run(async () => {
                await privateFile(path, data);
                form.reset();
                toast.success(id ? 'Condition report saved' : 'Submitted for staff review');
            });
        }}>
            <label>{id ? 'Bike condition' : 'Document for manual verification'}
                <select name="kind" className="mt-1 w-full rounded border p-2" value={kind} onChange={e => setKind(e.target.value)}>
                    {id ? <>
                        {status !== 'completed' && <option value="before">Before ride</option>}
                        {status !== 'approved' && <option value="after">After ride</option>}
                    </> : <>
                        <option value="identity">Identity document</option>
                        <option value="licence">Driving licence</option>
                        <option value="vehicle">Vehicle registration</option>
                    </>}
                </select>
            </label>
            {kind === 'vehicle' && <select required name="bike" aria-label="Your bike" className="rounded border p-2">
                <option value="">Select your bike</option>
                {account?.bikes.map(bike => <option key={bike.id} value={bike.id}>{bike.title}</option>)}
            </select>}
            {id && <textarea className="rounded border p-2" name="note" maxLength={500} placeholder="Describe damage or record the bike’s condition" />}
            <label>JPEG, PNG or WebP · Up to 5 MB
                <input required type="file" name="image" accept="image/jpeg,image/png,image/webp" className="mt-2 w-full" />
            </label>
            <Button disabled={busy}>{id ? 'Save photo and report' : 'Submit document'}</Button>
        </form>
        {photos.isError && <p>Unable to load uploads.</p>}
        {photos.data?.map(row => <PhotoRow key={row.id} row={row} />)}
    </div>;
}

type Alert = { id: number; message: string; seen: boolean; created_at: string };
type Help = { id: number; booking_id: number; status: string; lat: number | null; lng: number; accuracy: number; created_at: string };

export function AssistancePanel({ id, renter, completed }: { id?: number; renter?: boolean; completed?: boolean }) {
    const requests = usePanel<Help[]>(id ? id + '/sos/' : 'sos/', 8000);
    const { busy, run } = useAction();
    const [locating, setLocating] = useState(false);
    const send = (booking: number, action: string, position?: object) => run(async () => {
        await apiRequest('/bookings/' + booking + '/sos/', { method: 'POST', body: JSON.stringify({ action, position }) });
        toast.success(action === 'request' ? 'SOS sent to owner and platform staff' : 'SOS updated');
    });
    function locate() {
        if (!navigator.geolocation) return toast.error('Location unavailable. Send without GPS.');
        setLocating(true);
        navigator.geolocation.getCurrentPosition(({ coords }) => {
            setLocating(false);
            void send(id!, 'request', { lat: coords.latitude, lng: coords.longitude, accuracy: coords.accuracy });
        }, () => {
            setLocating(false);
            toast.error('Location unavailable. Send without GPS.');
        }, { enableHighAccuracy: true, timeout: 8000 });
    }
    const active = requests.data?.filter(item => item.status !== 'resolved') ?? [];
    return <div className="space-y-2 text-sm">
        {requests.isError && <p>Unable to refresh SOS status.</p>}
        {id && renter && !completed && !active.length && <>
            <p>Alerts the owner and BoltBike staff in the app. For emergency services, call your local emergency number directly.</p>
            <div className="flex flex-wrap gap-2">
                <Button variant="destructive" disabled={busy || locating} onClick={locate}>{locating ? 'Finding location…' : 'Send SOS with GPS'}</Button>
                <Button variant="outline" disabled={busy || locating} onClick={() => send(id, 'request')}>Send without GPS</Button>
            </div>
        </>}
        {(!renter || completed) && requests.data && !active.length && <p>No open SOS requests.</p>}
        {active.map(item => <div key={item.id} className="space-y-2 rounded border border-red-300 p-3">
            <strong>SOS #{item.booking_id} · {item.status}</strong>
            <p>{new Date(item.created_at).toLocaleString()}</p>
            {item.lat != null && <a className="block underline" target="_blank" rel="noreferrer"
                href={`https://www.openstreetmap.org/?mlat=${item.lat}&mlon=${item.lng}`}>Open location ±{Math.round(item.accuracy)} m</a>}
            {!renter && item.status === 'requested' && <Button size="sm" disabled={busy} onClick={() => send(item.booking_id, 'acknowledged')}>Acknowledge</Button>}
            <Button variant="outline" size="sm" disabled={busy} onClick={() => send(item.booking_id, 'resolved')}>Mark resolved</Button>
        </div>)}
    </div>;
}

function Verification({ admin }: { admin: boolean }) {
    const account = usePanel<Account>('account/');
    return <>
        <EvidencePanel account={account.data} />
        {admin && <><h3 className="font-semibold">Pending staff review</h3>
            {account.isError && <p>Unable to load queue.</p>}
            {account.data?.queue.map(row => <PhotoRow key={row.id} row={row} review />)}
            {account.data?.queue.length === 0 && <p>No documents waiting.</p>}
        </>}
    </>;
}

export function AccountTools({ admin }: { admin: boolean }) {
    const alerts = usePanel<{ unread: number; items: Alert[] }>('notices/', 10000);
    const { run, busy } = useAction();
    return <>
        <Dialog>
            <DialogTrigger asChild><Button size="sm" variant="ghost" aria-label="KYC verification"><ShieldCheck size={18} />KYC</Button></DialogTrigger>
            <DialogContent className="max-h-[85vh] overflow-y-auto">
                <DialogHeader><DialogTitle>Document verification</DialogTitle></DialogHeader>
                <Verification admin={admin} />
            </DialogContent>
        </Dialog>
        <Dialog>
            <DialogTrigger asChild>
                <Button size="icon" variant="ghost" className="relative" aria-label="Notifications">
                    <Bell size={20} />
                    {!!alerts.data?.unread && <span className="absolute -right-1 -top-1 rounded-full bg-rose-600 px-1.5 text-xs text-white">{alerts.data.unread}</span>}
                </Button>
            </DialogTrigger>
            <DialogContent className="max-h-[85vh] overflow-y-auto">
                <DialogHeader><DialogTitle>Notifications</DialogTitle></DialogHeader>
                {admin && <AssistancePanel />}
                {alerts.isError && <p>Couldn’t load notifications.</p>}
                {alerts.data?.items.length === 0 && <p>You’re caught up.</p>}
                {!!alerts.data?.unread && <Button variant="outline" disabled={busy} onClick={() => run(() => apiRequest('/bookings/notices/', { method: 'POST' }))}>Mark all read</Button>}
                {alerts.data?.items.map(item => <div key={item.id} className={item.seen ? 'text-sm text-slate-600' : 'rounded bg-rose-50 p-3 text-sm font-medium'}>
                    {item.message}<time className="block text-xs font-normal">{new Date(item.created_at).toLocaleString()}</time>
                </div>)}
            </DialogContent>
        </Dialog>
    </>;
}
