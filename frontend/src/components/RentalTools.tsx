import { useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { bookingKeys } from '@/hooks/useBookings';
import { useRazorpayPayment } from '@/hooks/usePayments';
import type { Booking } from '@/lib/types/booking';
import { apiRequest } from '@/lib/utils/apiRequest';
import { privateFile, useAction } from '@/hooks/useRentalTools';
import { AssistancePanel, EvidencePanel } from './AccountTools';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';
import { Button } from './ui/button';

const rupees = (amount: number) => amount.toLocaleString('en-IN', { style: 'currency', currency: 'INR' });

function Billing({ booking, renter }: { booking: Booking; renter: boolean }) {
    const [now, setNow] = useState(Date.now);
    const [hours, setHours] = useState(1);
    const { busy, run } = useAction();
    const client = useQueryClient();
    const { payForBooking, isPaying } = useRazorpayPayment();
    const active = booking.status === 'active';
    const { billing, id } = booking;
    useEffect(() => {
        if (!active) return;
        const interval = window.setInterval(() => setNow(Date.now()), 1000);
        return () => window.clearInterval(interval);
    }, [active]);

    const delta = Date.parse(booking.end_time) - now;
    const seconds = Math.floor(Math.abs(delta) / 1000);
    const clock = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
        .map(value => String(value).padStart(2, '0')).join(':');
    const rate = Number(billing.rate);
    const extra = Number(billing.extensions);
    const late = Number(billing.overtime);
    const estimate = Math.round(Math.ceil(-delta / 60000) * rate * 100 / 60) / 100;
    const canExtend = active && delta > 0 && booking.payment_status === 'completed';
    const due = !active && late > 0 && !billing.settled;
    const refresh = () => client.invalidateQueries({ queryKey: bookingKeys.all });
    async function pay() {
        try {
            await payForBooking({ bookingId: id, bikeTitle: canExtend ? hours + ' h extension' : 'Overtime', extraHours: canExtend ? hours : 0 });
        } catch {
            // Checkout displays the provider error. Refresh pending orders for recovery.
        } finally {
            await refresh();
        }
    }
    async function download() {
        const blob = await privateFile(id + '/invoice/');
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = 'BoltBike-' + id + '.pdf';
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    }
    return <div className="mb-3 space-y-3 rounded-xl border bg-slate-50 p-4 text-sm">
        {active ? <>
            <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className={delta <= 0 ? 'text-red-700' : 'text-slate-800'}>
                    {delta <= 0 ? 'Overdue' : 'Time remaining'} <span className="ml-2 font-mono text-xl">{clock}</span>
                </strong>
                <span>{rupees(rate)} / hour</span>
            </div>
            <p>Overtime runs until return verification, rounded up to the minute. Charges below ₹1 are waived.</p>
            {delta < 0 && <strong className="block text-red-700">Estimated overtime {rupees(estimate < 1 ? 0 : estimate)}</strong>}
        </> : <div className="flex flex-wrap gap-x-5 gap-y-1">
            <span>Base {rupees(Number(booking.total_price))}</span>
            <span>Extensions {rupees(extra)}</span>
            <span>Overtime {rupees(late)} {billing.settled && '· Paid'}</span>
            <strong>Total {rupees(Number(booking.total_price) + extra + late)}</strong>
        </div>}
        {active && extra > 0 && <p>Paid extensions {rupees(extra)}</p>}
        {renter && <div className="flex flex-wrap items-center gap-2">
            {canExtend && <select className="rounded border bg-white p-2" aria-label="Extension duration" value={hours}
                onChange={event => setHours(Number(event.target.value))}>
                {[1, 2, 4, 8, 24].map(value => <option key={value} value={value}>+{value} h</option>)}
            </select>}
            {(canExtend || due) && <Button disabled={busy || isPaying} size="sm" onClick={pay}>
                {canExtend ? 'Extend · ' + rupees(rate * hours) : 'Pay overtime · ' + rupees(late)}
            </Button>}
            {!active && <Button size="sm" variant="outline" disabled={busy} onClick={() => run(download)}>Download PDF invoice</Button>}
            {billing.pending.map(order => <Button key={order} size="sm" variant="outline" disabled={busy || isPaying} onClick={() => run(async () => {
                const result = await apiRequest<{ message?: string; status: string }>('/bookings/' + id + '/extra/', {
                    method: 'POST', body: JSON.stringify({ razorpay_order_id: order }),
                });
                await refresh();
                toast.info(result.message || result.status);
            })}>Check payment · {order.slice(-6)}</Button>)}
        </div>}
        {billing.review && <p role="alert">A payment requires refund review. Contact support with booking #{id}.</p>}
    </div>;
}

export function RentalTools({ booking, renter }: { booking: Booking; renter: boolean }) {
    if (!['approved', 'active', 'completed'].includes(booking.status)) return null;
    return <>
        {booking.status !== 'approved' && booking.billing && <Billing booking={booking} renter={renter} />}
        <div className="mb-4 flex flex-wrap gap-2">
            <Dialog>
                <DialogTrigger asChild><Button size="sm" variant="outline">Condition photos & damage</Button></DialogTrigger>
                <DialogContent className="max-h-[85vh] overflow-y-auto">
                    <DialogHeader><DialogTitle>Condition report · Booking #{booking.id}</DialogTitle></DialogHeader>
                    <EvidencePanel key={booking.status} id={booking.id} status={booking.status} />
                </DialogContent>
            </Dialog>
            {booking.status !== 'approved' && <Dialog>
                <DialogTrigger asChild><Button size="sm" variant="outline" className="border-red-200 text-red-700">SOS assistance</Button></DialogTrigger>
                <DialogContent>
                    <DialogHeader><DialogTitle>Assistance · Booking #{booking.id}</DialogTitle></DialogHeader>
                    <AssistancePanel completed={booking.status === "completed"} id={booking.id} renter={renter} />
                </DialogContent>
            </Dialog>}
        </div>
    </>;
}
