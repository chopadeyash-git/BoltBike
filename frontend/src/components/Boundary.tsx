import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { bookingKeys } from '@/hooks/useBookings';
import { apiRequest } from '@/lib/utils/apiRequest';
import type { Booking } from '@/lib/types/booking';

import { colors, type Zone } from '@/lib/types/zone';

const labels = { inside: 'Inside boundary', near: 'Approaching boundary', outside: 'Outside boundary' };

export function ZoneStatus({ zone }: { zone: Zone }) {
    const delta = zone.radius - zone.distance;
    return <div role="status" className="space-y-1 text-sm" style={{ color: colors[zone.state] }}>
        <strong>{labels[zone.state]}</strong>
        <div className="h-2 overflow-hidden rounded-full bg-slate-200">
            <div className="h-full bg-current" style={{ width: Math.min(100, zone.distance / zone.radius * 100) + '%' }} />
        </div>
        <p>{zone.distance.toFixed(2)} km from pickup · {Math.abs(delta).toFixed(2)} km {delta >= 0 ? 'remaining' : 'beyond'} · {zone.radius} km limit</p>
    </div>;
}

type Crossing = {
    id: number;
    booking_id: number;
    state: 'outside' | 'returned';
    recorded_at: string;
    distance_km: number;
    booking__radius_km: number;
};

export function BoundaryHistory({ id }: { id?: number }) {
    const [open, setOpen] = useState(false);
    const events = useQuery({
        queryKey: ['boundary-events', id],
        queryFn: () => apiRequest<Crossing[]>(id ? '/bookings/' + id + '/boundary/' : '/bookings/boundary-events/'),
        enabled: open,
        refetchInterval: open ? 10000 : false,
        gcTime: 0,
        retry: false,
    });
    return <details className="mb-4 rounded-lg border bg-white p-3 text-sm" onToggle={e => setOpen(e.currentTarget.open)}>
        <summary className="cursor-pointer font-medium">{id ? 'Boundary history' : 'Rental boundary alerts · Latest 50'}</summary>
        {open && (events.isError ? <p>Couldn’t load alerts.</p> : !events.data ? <p>Loading…</p> :
            events.data.length === 0 ? <p>No crossings recorded.</p> :
            events.data.map(event => <div key={event.id} className="mt-2 flex flex-wrap gap-x-3 border-t pt-2">
                <strong className={event.state === 'outside' ? 'text-red-700' : 'text-emerald-700'}>
                    #{event.booking_id} · {event.state === 'outside' ? 'Exited' : 'Returned'}
                </strong>
                <span>{event.distance_km.toFixed(2)} km from pickup · {event.booking__radius_km} km limit</span>
                <time>{new Date(event.recorded_at).toLocaleString()}</time>
            </div>))}
    </details>;
}

export function RentalBoundary({ booking, renter }: { booking: Booking; renter: boolean }) {
    const client = useQueryClient();
    const [saving, setSaving] = useState(false);
    const editable = !renter && ['requested', 'approved'].includes(booking.status);
    const radius = booking.radius_km;
    async function save(value: number) {
        setSaving(true);
        try {
            await apiRequest('/bookings/' + booking.id + '/boundary/', {
                method: 'PUT', body: JSON.stringify({ radius: value }),
            });
            await client.invalidateQueries({ queryKey: bookingKeys.all });
            toast.success('Rental boundary updated');
        } catch (error) {
            toast.error(error instanceof Error ? error.message : 'Could not update radius');
        } finally {
            setSaving(false);
        }
    }
    if (editable) return <label className="mb-4 flex items-center gap-3 text-sm">
        Rental radius from pickup
        <select className="rounded-md border bg-white p-2" value={radius} disabled={saving} onChange={e => save(Number(e.target.value))}>
            {[0, 5, 10, 25, 50, 100].map(km => <option key={km} value={km}>{km ? km + ' km' : 'Off'}</option>)}
        </select>
    </label>;
    if (!radius || booking.status === 'cancelled') return null;
    return <>
        <p className="mb-2 text-sm font-medium">Rental radius · {radius} km from pickup</p>
        {['active', 'completed'].includes(booking.status) && <BoundaryHistory id={booking.id} />}
    </>;
}
