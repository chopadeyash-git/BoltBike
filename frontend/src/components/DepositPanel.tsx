import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck } from 'lucide-react';
import { toast } from 'sonner';
import { bookingKeys } from '@/hooks/useBookings';
import { useRazorpayPayment } from '@/hooks/usePayments';
import type { Booking } from '@/lib/types/booking';
import { apiRequest } from '@/lib/utils/apiRequest';
import { Button } from './ui/button';

const labels = {
    due: 'Due before pickup', pending: 'Awaiting payment confirmation', held: 'Collected',
    proposed: 'Review deduction', refunding: 'Refund in progress', refunded: 'Refund processed',
    retained: 'Full deduction agreed', failed: 'Refund failed · Contact support',
};
type Event = { id: number; action: string; created_at: string; deduction: string; reason: string };

export default function DepositPanel({ booking, renter }: { booking: Booking; renter: boolean }) {
    const deposit = booking.deposit!;
    const { status, amount, reason, deduction, revision } = deposit;
    const [busy, setBusy] = useState(false);
    const [history, setHistory] = useState(false);
    const [claim, setClaim] = useState('');
    const [note, setNote] = useState('');
    const client = useQueryClient();
    const { payForBooking, isPaying } = useRazorpayPayment();
    const path = '/payments/deposits/' + booking.id + '/';
    const events = useQuery({
        queryKey: ['deposit-history', booking.id, revision],
        queryFn: () => apiRequest<Event[]>(path),
        enabled: history, gcTime: 0,
    });
    const refund = (Number(amount) - Number(deduction)).toFixed(2);
    const cancelled = booking.status === 'cancelled';
    const completed = booking.status === 'completed';
    const waiting = status === 'due' || status === 'pending';
    const review = status === 'proposed';
    const payable = booking.status === 'approved' && booking.payment_status === 'completed';
    const refresh = () => client.invalidateQueries({ queryKey: bookingKeys.all });

    async function act(action: string) {
        setBusy(true);
        try {
            await apiRequest(path, {
                method: 'POST',
                body: JSON.stringify({ action, revision, deduction: claim, reason: note }),
            });
            setClaim('');
            setNote('');
        } catch (error) {
            toast.error(error instanceof Error ? error.message : 'Deposit update failed.');
        } finally {
            await refresh();
            setBusy(false);
        }
    }

    async function checkout() {
        try {
            await payForBooking({ bookingId: booking.id, bikeTitle: 'Refundable deposit', deposit: true });
        } catch {
            // Checkout displays the error. Refresh to offer verification after an interrupted payment.
        } finally {
            await refresh();
        }
    }

    if (cancelled && status === 'due') return null;
    return <fieldset disabled={busy || isPaying} className="mb-4 min-w-0 space-y-3 rounded-xl border border-teal-200 bg-teal-50/50 p-4 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className="flex items-center gap-2"><ShieldCheck size={18} />Security deposit · ₹{amount}</strong>
            <span className="font-medium">{cancelled && status === 'held' ? 'Available for release' : labels[status]}</span>
        </div>
        {waiting && !cancelled && <p>Pay separately after approval and rental payment. The owner releases the deposit after return.</p>}
        {reason && <p className="break-words">Damage deduction ₹{deduction} · {reason}</p>}
        {(review || status === 'refunding' || status === 'refunded') && <p>Refund to original payment method · ₹{refund} {deposit.refund_id}</p>}
        <div className="flex flex-wrap gap-2">
            {waiting && renter && payable && <Button size="sm" onClick={checkout}>Pay deposit ₹{amount}</Button>}
            {status === 'pending' && renter && <Button size="sm" variant="outline" onClick={() => act('verify')}>Check payment</Button>}
            {(status === 'held' || review) && (cancelled || (completed && !renter)) &&
                <Button size="sm" onClick={() => {
                    if (window.confirm('Refund the entire ₹' + amount + ' deposit?')) void act('release');
                }}>Release full deposit</Button>}
            {review && renter && <>
                <Button size="sm" onClick={() => {
                    if (window.confirm('Accept ₹' + deduction + ' for damage and receive ₹' + refund + ' back?')) void act('accept');
                }}>Accept deduction</Button>
                <Button size="sm" variant="outline" onClick={() => act('reject')}>Decline deduction</Button>
            </>}
            {status === 'refunding' && <Button size="sm" onClick={() => act('check')}>Check refund</Button>}
            {revision > 0 && <Button size="sm" variant="outline" onClick={() => setHistory(!history)}>{history ? 'Hide history' : 'Deposit history'}</Button>}
        </div>
        {completed && !renter && status === 'held' && <details>
            <summary className="cursor-pointer font-medium">Propose a damage deduction</summary>
            <p className="my-2">Add an after-ride photo under Condition photos & damage. The renter reviews your proposal.</p>
            <form className="flex flex-wrap gap-2" onSubmit={event => { event.preventDefault(); void act('propose'); }}>
                <input required type="number" min="0.01" max={amount} step="0.01" className="w-32 rounded border p-2" placeholder="Amount ₹" aria-label="Deduction in rupees" value={claim} onChange={e => setClaim(e.target.value)} />
                <input required maxLength={500} className="min-w-0 flex-1 rounded border p-2" placeholder="Reason for deduction" aria-label="Reason for deduction" value={note} onChange={e => setNote(e.target.value)} />
                <Button disabled={!note.trim()}>Send proposal</Button>
            </form>
        </details>}
        {history && <div className="space-y-1 border-t pt-2">
            {events.isError && <p>Couldn’t load deposit history.</p>}
            {events.data?.map(event => <p key={event.id} className="break-words">
                {new Date(event.created_at).toLocaleString()} · {event.action} {event.reason && ' · ₹' + event.deduction + ' ' + event.reason}
            </p>)}
        </div>}
    </fieldset>;
}
