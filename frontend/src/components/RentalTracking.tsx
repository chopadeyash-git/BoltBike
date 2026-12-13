import { colors, type Zone } from '@/lib/types/zone';
import { ZoneStatus } from './Boundary';
import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { LocateFixed } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { apiRequest } from '@/lib/utils/apiRequest';
import type { Booking } from '@/lib/types/booking';

type Point = { zone?: Zone | null; session?: string; lat: number; lng: number; accuracy: number; speed: number | null };
type Track = { points: Point[]; updated: string };

function RouteMap({ points, cursor }: { points: Point[]; cursor?: number }) {
    const [expanded, setExpanded] = useState(false);
    const node = useRef<HTMLDivElement>(null);
    const layers = useRef<{ map: L.Map; line: L.Polyline; dot: L.CircleMarker; area: L.Circle }>();

    useEffect(() => {
        const map = L.map(node.current!, { scrollWheelZoom: false });
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        }).addTo(map);
        layers.current = {
            map,
            line: L.polyline([], { color: '#0f766e', weight: 5 }).addTo(map),
            area: L.circle([0, 0], { stroke: false, fillOpacity: 0.12 }).addTo(map),
            dot: L.circleMarker([0, 0], { radius: 9, color: 'white', fillColor: '#0f766e', fillOpacity: 1 }).addTo(map),
        };
        const resize = new ResizeObserver(() => map.invalidateSize());
        resize.observe(node.current!);
        return () => {
            resize.disconnect();
            map.remove();
        };
    }, []);

    useEffect(() => {
        const { map, line } = layers.current!;
        const segments: Point[][] = [];
        points.forEach((point, i) => {
            if (!i || points[i - 1].session !== point.session) segments.push([]);
            segments[segments.length - 1].push(point);
        });
        line.setLatLngs(segments);
        const zone = points[points.length - 1].zone;
        if (zone) {
            const color = colors[zone.state];
            const circle = L.circle(zone.center, { radius: zone.radius * 1000, color, weight: 2, fillOpacity: 0.08 }).addTo(map);
            const center = L.circleMarker(zone.center, { radius: 4, color }).bindTooltip('Pickup').addTo(map);
            map.fitBounds(circle.getBounds().extend(line.getBounds()), { padding: [15, 15], animate: false });
            return () => {
                circle.remove();
                center.remove();
            };
        }
        if (points[0].session) map.fitBounds(line.getBounds(), { padding: [24, 24], maxZoom: 16 });
        else map.setView(points[points.length - 1], map.getZoom() ?? 16);
    }, [points]);

    useEffect(() => {
        const { dot, area } = layers.current!;
        const current = points[cursor ?? points.length - 1];
        dot.setLatLng(current);
        area.setLatLng(current).setRadius(current.accuracy);
    }, [points, cursor]);

    useEffect(() => {
        if (!expanded) return;
        const escape = (event: KeyboardEvent) => {
            if (event.key === 'Escape') setExpanded(false);
        };
        window.addEventListener('keydown', escape);
        return () => window.removeEventListener('keydown', escape);
    }, [expanded]);

    return (
        <div className={expanded ? 'fixed inset-0 z-[100] bg-white' : 'relative h-64 isolate'}>
            <div ref={node} aria-label="Recent GPS route" className="h-full w-full rounded-lg isolate" />
            <Button className="absolute right-3 top-3" variant="secondary" size="sm"
                onClick={() => setExpanded(!expanded)}>
                {expanded ? 'Exit full screen' : 'Full screen'}
            </Button>
        </div>
    );
}

export default function RentalTracking({ booking, renter }: { booking: Booking; renter: boolean }) {
    const [saveRoute, setSaveRoute] = useState(false);
    const [open, setOpen] = useState(false);
    const [track, setTrack] = useState<Track>();
    const [error, setError] = useState('');
    const url = '/bookings/' + booking.id + '/tracking/';
    const end = Date.parse(booking.end_time);

    useEffect(() => {
        if (!open) return;
        let closed = false;
        let session: string | undefined;
        let timer: number;
        const stop = () => {
            if (closed) return;
            closed = true;
            window.clearTimeout(timer);
            setOpen(false);
            setTrack(undefined);
            if (session) {
                apiRequest(url, { method: 'DELETE', body: JSON.stringify({ session }), keepalive: true })
                    .catch(() => setError('Sharing stopped locally. The last fix may remain visible for 45 seconds.'));
            }
        };
        const poll = async () => {
            try {
                if (Date.now() >= end) return stop();
                let data: Track;
                if (renter) {
                    if (!navigator.geolocation || !window.isSecureContext) throw new Error('GPS requires HTTPS or localhost and a location-enabled browser.');
                    const fix = await new Promise<GeolocationPosition>((resolve, reject) =>
                        navigator.geolocation.getCurrentPosition(resolve, reject, {
                            enableHighAccuracy: true, maximumAge: 0, timeout: 15000,
                        })
                    );
                    if (closed || Date.now() >= end) return stop();
                    if (!session) {
                        const start = await apiRequest<{ session: string }>(url, { method: 'PUT', body: JSON.stringify({ save_route: saveRoute }), signal: AbortSignal.timeout(10000) });
                        if (closed) return;
                        session = start.session;
                    }
                    const { latitude: lat, longitude: lng, accuracy, speed } = fix.coords;
                    data = await apiRequest<Track>(url, {
                        method: 'POST', body: JSON.stringify({ session, lat, lng, accuracy, speed }),
                        signal: AbortSignal.timeout(10000),
                    });
                } else {
                    data = await apiRequest<Track>(url, { signal: AbortSignal.timeout(10000) });
                }
                if (closed) return;
                setTrack(data.points.length ? data : undefined);
                timer = window.setTimeout(poll, 5000);
            } catch (err) {
                if (closed) return;
                stop();
                setError(err instanceof Error ? err.message : 'GPS unavailable. Allow location access and try again.');
            }
        };
        void poll();
        window.addEventListener('pagehide', stop);
        return () => {
            window.removeEventListener('pagehide', stop);
            stop();
        };
    }, [open, url, renter, end, saveRoute]);

    const elapsed = track ? Math.max(0, Math.floor((Date.parse(track.updated) - Date.parse(booking.start_time)) / 60000)) : 0;
    const last = track?.points[track.points.length - 1];
    const distance = track?.points.reduce((sum, point, i, route) =>
        i ? sum + L.latLng(route[i - 1]).distanceTo(point) : sum, 0) ?? 0;

    return (
        <section className="mb-4 space-y-3 rounded-xl border bg-slate-50 p-4 text-sm text-slate-700">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="flex items-center gap-2 font-semibold"><LocateFixed size={18} />Live GPS</h3>
                {(!renter || open) && (
                    <Button size="sm" variant={open ? 'outline' : 'default'} onClick={() => {
                        setError('');
                        setOpen(!open);
                    }}>
                        {renter ? 'Stop sharing' : (open ? 'Close map' : 'Track ride')}
                    </Button>
                )}
            </div>
            {renter && booking.radius_km > 0 && <p>Start sharing at pickup. The first GPS fix within 100 m accuracy sets the center. Crossings are logged for both parties and admins, and emailed to you and the owner.</p>}
            {renter && !open && <>
                <p>Share your phone’s location with the owner. Keep this page open. Recorded routes are private to you and saved until you delete them.</p>
                <div className="flex flex-wrap gap-2">
                    {[true, false].map(record => (
                        <Button key={String(record)} size="sm" variant={record ? 'default' : 'outline'} onClick={() => {
                            setError('');
                            setSaveRoute(record);
                            setOpen(true);
                        }}>
                            {record ? 'Share and record ride' : 'Share live only'}
                        </Button>
                    ))}
                </div>
            </>}
            {renter && open && last && <p role="status" className="font-medium text-teal-800">
                {saveRoute ? 'Recording for replay · GPS point saved' : 'Live sharing only · Replay recording is off'}
            </p>}
            {error && <p role="alert" className="text-red-700">{error}</p>}
            {open && !last && <p role="status">{renter ? 'Getting GPS location…' : 'Waiting for the renter to share a current location…'}</p>}
            {open && track && last && <>
                {last.zone && <ZoneStatus zone={last.zone} />}
                {last.zone === null && <p>Waiting for GPS accuracy within 100 m to check the boundary.</p>}
                <RouteMap points={track.points} />
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs font-medium">
                    <span className="text-teal-700">Updated {new Date(track.updated).toLocaleTimeString()}</span>
                    <span>Rental time {Math.floor(elapsed / 60)}h {elapsed % 60}m</span>
                    <span>Accuracy ±{Math.round(last.accuracy)} m</span>
                    <span>{last.speed == null ? 'Speed unavailable' : Math.round(last.speed * 3.6) + ' km/h'}</span>
                    <span>Recent route ≈ {(distance / 1000).toFixed(2)} km</span>
                </div>
            </>}
        </section>
    );
}

type SavedPoint = Point & { recorded_at: string; session: string };

const demoRoute: SavedPoint[] = [
    [18.5203, 73.8412], [18.5210, 73.8414], [18.5217, 73.8416],
    [18.5224, 73.8419], [18.5231, 73.8422], [18.5238, 73.8425],
    [18.5245, 73.8428], [18.5252, 73.8431], [18.5259, 73.8435],
    [18.5266, 73.8439], [18.5273, 73.8443], [18.5280, 73.8447],
].map(([lat, lng], i) => ({
    lat, lng, session: 'demo', accuracy: 5, speed: null,
    recorded_at: new Date(i * 15000).toISOString(),
}));

export function RideHistory({ id }: { id: number }) {
    const [empty, setEmpty] = useState(false);
    const [points, setPoints] = useState<SavedPoint[]>([]);
    const [index, setIndex] = useState(0);
    const [playing, setPlaying] = useState(false);
    const [rate, setRate] = useState(1);
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState('');
    const url = '/bookings/' + id + '/history/';
    const last = points.length - 1;
    const current = points[index];
    const demo = points === demoRoute;
    const distance = useMemo(() => points.reduce((total, point, i) => {
        const previous = points[i - 1];
        if (!previous || previous.session !== point.session) return total;
        return total + L.latLng(previous).distanceTo(point);
    }, 0), [points]);

    useEffect(() => {
        if (!playing) return;
        if (index >= last) {
            setPlaying(false);
            return;
        }
        const timer = window.setTimeout(() => setIndex(index + 1), 600 / rate);
        return () => window.clearTimeout(timer);
    }, [playing, index, last, rate]);

    const manageRoute = async (remove: boolean) => {
        if (remove && !window.confirm('Permanently delete the saved route for this rental?')) return;
        setEmpty(false);
        setBusy(true);
        setPlaying(false);
        setMessage('');
        try {
            if (remove) {
                await apiRequest(url, { method: 'DELETE' });
                setPoints([]);
                setMessage('Route deleted.');
            } else {
                const data = await apiRequest<{ points: SavedPoint[] }>(url);
                setPoints(data.points);
                setEmpty(data.points.length === 0);
            }
            setIndex(0);
        } catch {
            setMessage('Could not ' + (remove ? 'delete' : 'load') + ' this route. Try again.');
        } finally {
            setBusy(false);
        }
    };

    return (
        <section className="mb-4 space-y-3 text-sm">
            {!current ? <Button size="sm" variant="outline" disabled={busy} onClick={() => manageRoute(false)}>
                {busy ? 'Loading…' : 'Ride history'}
            </Button> : <>
                <div className="flex flex-wrap items-center justify-between gap-2">
                    <strong>{demo ? "Sample route · Simulated" : "Recorded distance"} ≈ {(distance / 1000).toFixed(2)} km</strong>
                    <span>{demo ? current.recorded_at.slice(14, 19) : new Date(current.recorded_at).toLocaleString()}</span>
                    <Button size="sm" variant="ghost" onClick={() => {
                        setPlaying(false);
                        setPoints([]);
                        setIndex(0);
                    }}>Close replay</Button>
                </div>
                <RouteMap points={points} cursor={index} />
                <input className="w-full" aria-label="Ride position" type="range" min={0} max={last}
                    value={index} onChange={e => setIndex(Number(e.target.value))} />
                <div className="flex flex-wrap items-center gap-3">
                    <Button size="sm" disabled={!last || busy} onClick={() => {
                        if (index === last) setIndex(0);
                        setPlaying(!playing);
                    }}>{playing ? 'Pause' : 'Play ride'}</Button>
                    <select aria-label="Replay speed" className="rounded border p-2" value={rate}
                        onChange={e => setRate(Number(e.target.value))}>
                        {[1, 2, 4, 8].map(speed => <option key={speed} value={speed}>{speed}×</option>)}
                    </select>
                    <span>Point {index + 1} of {points.length}</span>
                    {!demo && <Button size="sm" variant="ghost" className="ml-auto text-red-700" disabled={busy}
                        onClick={() => manageRoute(true)}>Delete route</Button>}
                </div>
            </>}
            {empty && !current && <div className="space-y-2 rounded-lg bg-slate-50 p-3">
                <p>This ride has no saved route. For your next rental, select <strong>Share and record ride</strong> under Live GPS.</p>
                <Button size="sm" variant="outline" onClick={() => {
                    setPoints(demoRoute);
                    setIndex(0);
                    setPlaying(true);
                }}>Play sample ride</Button>
            </div>}
            {message && <p role="status">{message}</p>}
        </section>
    );
}
