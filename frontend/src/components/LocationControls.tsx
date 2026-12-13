import { useEffect, useRef, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { LocateFixed } from 'lucide-react';
import { Button } from './ui/button';
import type { SearchArea, Coordinates } from '@/lib/types/bike';

function Locate({ onLocate }: { onLocate: (coords: Coordinates) => void }) {
    const [error, setError] = useState('');
    const [busy, setBusy] = useState(false);
    function locate() {
        if (!navigator.geolocation || !window.isSecureContext) {
            setError('Location requires HTTPS or localhost.');
            return;
        }
        setBusy(true);
        setError('');
        navigator.geolocation.getCurrentPosition(({ coords }) => {
            setBusy(false);
            onLocate({ lat: coords.latitude, lng: coords.longitude });
        }, err => {
            setBusy(false);
            setError(err.code === 1 ? 'Allow location in browser settings and try again.' : 'Location unavailable. Try again.');
        }, { enableHighAccuracy: true, timeout: 12000, maximumAge: 30000 });
    }
    return <>
        <Button type="button" size="sm" variant="outline" onClick={locate} disabled={busy}>
            <LocateFixed size={16} />{busy ? 'Locating…' : 'Use my location'}
        </Button>
        {error && <span role="alert" className="text-sm text-red-700">{error}</span>}
    </>;
}

export function NearbyFilter({ area, onChange }: { area?: SearchArea; onChange: (area?: SearchArea) => void }) {
    const [radius, setRadius] = useState(5);
    return <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border bg-white p-4">
        <strong className="text-sm">Nearby bikes</strong>
        <div className="flex rounded-lg bg-slate-100 p-1">
            {[5, 10, 25].map(km => <button type="button" key={km} aria-pressed={km === radius}
                className={'rounded-md px-3 py-1.5 text-sm font-medium ' + (km === radius ? 'bg-white text-rose-600 shadow-sm' : 'text-slate-600')}
                onClick={() => {
                    setRadius(km);
                    if (area) onChange({ ...area, radius: km });
                }}>{km} km</button>)}
        </div>
        <Locate onLocate={coords => onChange({ ...coords, radius })} />
        {area && <Button size="sm" variant="ghost" onClick={() => onChange()}>Clear location</Button>}
        <p className="basis-full text-xs text-slate-600">{area
            ? 'Available bikes within ' + area.radius + ' km · Straight-line distance to pickup'
            : 'Use GPS once to search available pickup points, or browse all locations.'}</p>
    </div>;
}

export function PickupPin({ value, onChange }: { value?: Coordinates; onChange: (value?: Coordinates) => void }) {
    const node = useRef<HTMLDivElement>(null);
    const map = useRef<L.Map>();
    const callback = useRef(onChange);
    callback.current = onChange;
    useEffect(() => {
        const instance = L.map(node.current!, { scrollWheelZoom: false }).setView([18.52, 73.856], 11);
        map.current = instance;
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; OpenStreetMap contributors',
        }).addTo(instance);
        instance.on('click', ({ latlng }) => callback.current({ lat: latlng.lat, lng: latlng.wrap().lng }));
        return () => { instance.remove(); };
    }, []);
    const lat = value?.lat;
    const lng = value?.lng;
    useEffect(() => {
        if (lat == null || lng == null || !map.current) return;
        const instance = map.current;
        const marker = L.circleMarker([lat, lng], { radius: 9, color: 'white', fillOpacity: 1, fillColor: '#e11d48' }).addTo(instance);
        instance.setView([lat, lng], Math.max(instance.getZoom(), 15));
        return () => { marker.remove(); };
    }, [lat, lng]);
    return <div className="mt-4 space-y-2">
        <strong className="text-sm">Public pickup pin</strong>
        <p className="text-sm text-slate-600">Click the map to mark a public meeting point for nearby searches. Anyone browsing bikes can see this pin.</p>
        <div className="flex flex-wrap items-center gap-2">
            <Locate onLocate={onChange} />
            {value && <Button type="button" size="sm" variant="ghost" onClick={() => onChange()}>Remove pin</Button>}
        </div>
        <div className="isolate h-60 rounded-xl" ref={node} aria-label="Choose the public pickup point" />
    </div>;
}
