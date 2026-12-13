import { useQueryClient } from '@tanstack/react-query';
import { bookingKeys } from '@/hooks/useBookings';
import { useAction } from '@/hooks/useRentalTools';
import { apiRequest } from '@/lib/utils/apiRequest';
import type { Booking } from '@/lib/types/booking';
import { Button } from './ui/button';

export default function RefundPanel({ booking }: { booking: Booking }) {
    const client = useQueryClient();
    const { busy, run } = useAction();
    const row = booking.cancellation;
    if (!row) return null;
    const preview = row.status === 'preview';
    const pending = ['queued', 'retry', 'pending', 'checking'].includes(row.status);
    const paid = Number(row.amount) + Number(row.fee) > 0;
    const latest = row.history?.[row.history.length - 1];
    const check = () => run(async () => {
        await apiRequest('/bookings/' + booking.id + '/check-refund/', { method: 'POST' });
        await client.invalidateQueries({ queryKey: bookingKeys.all });
    });
    return <section className="mb-3 space-y-2 rounded-lg border bg-white p-3 text-sm text-slate-800">
        <strong>{preview ? 'Refund preview' : latest?.label}</strong>
        {paid ? <>
            <div className="flex justify-between"><span>Cancellation fee</span><span>₹{row.fee}</span></div>
            <div className="flex justify-between font-semibold text-teal-800">
                <span>Rental refund · {row.percent}%</span><span>₹{row.amount}</span>
            </div>
        </> : preview && <p>No confirmed payment. Any captured rental payment qualifies for a {row.percent}% refund.</p>}
        {preview && row.percent === 50 && <p>The scheduled pickup is less than 24 hours away or already due.</p>}
        {preview && booking.deposit?.status === 'held' && <p>Separate deposit refund · ₹{booking.deposit.amount}</p>}
        {row.refund_id && <p className="break-all">Razorpay reference · {row.refund_id}</p>}
        {row.status === 'review' && <p>Contact support with booking #{booking.id}.</p>}
        {pending && <Button size="sm" variant="outline" disabled={busy} onClick={check}>
            {busy ? 'Checking…' : 'Check refund status'}
        </Button>}
        {row.history && <details>
            <summary className="cursor-pointer">Transaction history</summary>
            {row.history.map((event, index) => <p className="mt-2 text-xs" key={index}>
                {new Date(event.time).toLocaleString()} · {event.label}
            </p>)}
        </details>}
    </section>;
}
