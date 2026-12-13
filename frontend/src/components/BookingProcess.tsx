import { useState } from 'react';
import { Calendar, CreditCard, CheckCircle, Loader, ShieldCheck, AlertCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';
import { useCreateBooking } from '@/hooks/useBookings';
import { useRazorpayPayment } from '@/hooks/usePayments';

interface BookingProcessProps {
    bikeId: number;
    bikeTitle: string;
    hourlyRate?: number;
    dailyRate: number;
    deposit: number;
    onClose: () => void;
    onSuccess?: (bookingId: number) => void;
}

const formatLocalDate = (date: Date) => {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
};

const BookingProcess = ({ bikeId, bikeTitle, hourlyRate, dailyRate, deposit, onClose, onSuccess }: BookingProcessProps) => {
    const todayStr = formatLocalDate(new Date());
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const dayAfter = new Date();
    dayAfter.setDate(dayAfter.getDate() + 2);

    const [step, setStep] = useState(1);
    const [bookingId, setBookingId] = useState<number | null>(null);
    const [paymentId, setPaymentId] = useState<string | null>(null);
    const [validationError, setValidationError] = useState<string | null>(null);
    const [bookingData, setBookingData] = useState({
        startDate: formatLocalDate(tomorrow),
        endDate: formatLocalDate(dayAfter),
        startTime: '09:00',
        endTime: '09:00',
    });
    const createBooking = useCreateBooking();
    const { payForBooking, isPaying } = useRazorpayPayment();

    const calculateDuration = () => {
        if (!bookingData.startDate || !bookingData.endDate || !bookingData.startTime || !bookingData.endTime) {
            return { days: 0, hours: 0, totalHours: 0 };
        }

        const startDateTime = new Date(`${bookingData.startDate}T${bookingData.startTime}`);
        const endDateTime = new Date(`${bookingData.endDate}T${bookingData.endTime}`);
        const diffTime = endDateTime.getTime() - startDateTime.getTime();
        const totalHours = diffTime / (1000 * 60 * 60);
        const days = Math.floor(totalHours / 24);
        const hours = totalHours % 24;

        return {
            days: Math.max(0, days),
            hours: Math.max(0, hours),
            totalHours: Math.max(1, totalHours),
        };
    };

    const calculatePrice = () => {
        const duration = calculateDuration();
        if (duration.totalHours >= 24) {
            const totalDays = duration.totalHours / 24;
            return totalDays * Number(dailyRate);
        }
        const hourlyPrice = hourlyRate ? Number(hourlyRate) : Number(dailyRate) / 24;
        return duration.totalHours * hourlyPrice;
    };

    const formatDurationLabel = () => {
        const { days, hours, totalHours } = calculateDuration();
        if (totalHours < 24) {
            return `${Math.ceil(totalHours)} hour(s)`;
        }
        const wholeHours = Math.round(hours);
        return wholeHours > 0 ? `${days} day(s) ${wholeHours} hr(s)` : `${days} day(s)`;
    };

    const totalAmount = calculatePrice();

    const handleInputChange = (field: string, value: string) => {
        setValidationError(null);
        setBookingData((prev) => ({ ...prev, [field]: value }));
    };

    const validateDateTimeSelection = () => {
        if (!bookingData.startDate || !bookingData.endDate || !bookingData.startTime || !bookingData.endTime) {
            const msg = 'Please select start and end dates and times.';
            setValidationError(msg);
            toast.error(msg);
            return false;
        }

        const startDateTime = new Date(`${bookingData.startDate}T${bookingData.startTime}`);
        const endDateTime = new Date(`${bookingData.endDate}T${bookingData.endTime}`);

        if (startDateTime <= new Date()) {
            const msg = 'Start date and time must be in the future.';
            setValidationError(msg);
            toast.error(msg);
            return false;
        }

        if (endDateTime <= startDateTime) {
            const msg = 'End date and time must be after start date and time.';
            setValidationError(msg);
            toast.error(msg);
            return false;
        }

        const diffHours = (endDateTime.getTime() - startDateTime.getTime()) / (1000 * 60 * 60);
        if (diffHours < 1) {
            const msg = 'Minimum booking duration is 1 hour.';
            setValidationError(msg);
            toast.error(msg);
            return false;
        }

        setValidationError(null);
        return true;
    };

    const handleNextStep = () => {
        if (step === 1 && !validateDateTimeSelection()) {
            return;
        }
        setStep(2);
    };

    const handlePayAndConfirm = async () => {
        try {
            let activeBookingId = bookingId;

            if (!activeBookingId) {
                const startDateTime = new Date(`${bookingData.startDate}T${bookingData.startTime}`);
                const endDateTime = new Date(`${bookingData.endDate}T${bookingData.endTime}`);

                const response = await createBooking.mutateAsync({
                    bike_id: bikeId,
                    expected_deposit: deposit,
                    start_time: startDateTime.toISOString(),
                    end_time: endDateTime.toISOString(),
                });

                if (!response.data?.id) {
                    throw new Error('Booking creation failed.');
                }
                activeBookingId = response.data.id;
                setBookingId(activeBookingId);
            }

            await payForBooking({
                bookingId: activeBookingId,
                bikeTitle,
                onVerified: (rzpPaymentId) => {
                    setPaymentId(rzpPaymentId);
                    setStep(3);
                    onSuccess?.(activeBookingId!);
                },
            });
        } catch (error) {
            console.error('Booking/payment step did not complete:', error);
        }
    };

    const steps = [
        { number: 1, title: 'Dates & Time', icon: Calendar },
        { number: 2, title: 'Review & Pay', icon: CreditCard },
        { number: 3, title: 'Confirmed', icon: CheckCircle },
    ];

    const isProcessing = createBooking.isPending || isPaying;

    return (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center p-4 z-50">
            <Card className="w-full max-w-2xl max-h-[90vh] overflow-y-auto">
                <CardHeader>
                    <div className="flex items-center justify-between">
                        <CardTitle>Book {bikeTitle}</CardTitle>
                        <Button variant="ghost" onClick={onClose}>
                            ×
                        </Button>
                    </div>

                    {/* Progress Steps */}
                    <div className="flex items-center justify-between mt-4">
                        {steps.map((stepItem, index) => (
                            <div key={stepItem.number} className="flex items-center">
                                <div
                                    className={`flex items-center justify-center w-10 h-10 rounded-full border-2 ${
                                        step >= stepItem.number
                                            ? 'bg-rose-500 border-rose-500 text-white'
                                            : 'border-gray-300 text-gray-400'
                                    }`}
                                >
                                    <stepItem.icon className="h-5 w-5" />
                                </div>
                                <span
                                    className={`ml-2 text-sm ${
                                        step >= stepItem.number ? 'text-rose-500 font-medium' : 'text-gray-400'
                                    }`}
                                >
                                    {stepItem.title}
                                </span>
                                {index < steps.length - 1 && (
                                    <div
                                        className={`w-12 h-0.5 mx-4 ${
                                            step > stepItem.number ? 'bg-rose-500' : 'bg-gray-300'
                                        }`}
                                    />
                                )}
                            </div>
                        ))}
                    </div>
                </CardHeader>

                <CardContent className="space-y-6">
                    {step === 2 && <p className="mb-4 rounded-lg bg-slate-50 p-3 text-sm text-slate-700">
                        Approved rentals receive a full refund when you cancel at least 24 hours before pickup, or 50% later.
                        Pending requests and owner cancellations receive a full refund. Deposits are returned in full.
                    </p>}
                    {deposit > 0 && <p className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-950">
                        Refundable deposit ₹{deposit.toFixed(2)} · Pay separately after approval and before pickup.
                        The owner releases it after return. Damage deductions require your approval.
                    </p>}
                    {/* Step 1: Dates & Time */}
                    {step === 1 && (
                        <div className="space-y-4">
                            <h3 className="text-lg font-semibold">Select Dates &amp; Time</h3>
                            <div className="grid grid-cols-2 gap-4">
                                <div>
                                    <Label htmlFor="startDate">Start Date</Label>
                                    <Input
                                        id="startDate"
                                        type="date"
                                        value={bookingData.startDate}
                                        min={todayStr}
                                        onChange={(e) => handleInputChange('startDate', e.target.value)}
                                    />
                                </div>
                                <div>
                                    <Label htmlFor="endDate">End Date</Label>
                                    <Input
                                        id="endDate"
                                        type="date"
                                        value={bookingData.endDate}
                                        min={bookingData.startDate || todayStr}
                                        onChange={(e) => handleInputChange('endDate', e.target.value)}
                                    />
                                </div>
                                <div>
                                    <Label htmlFor="startTime">Start Time</Label>
                                    <Input
                                        id="startTime"
                                        type="time"
                                        value={bookingData.startTime}
                                        onChange={(e) => handleInputChange('startTime', e.target.value)}
                                    />
                                </div>
                                <div>
                                    <Label htmlFor="endTime">End Time</Label>
                                    <Input
                                        id="endTime"
                                        type="time"
                                        value={bookingData.endTime}
                                        onChange={(e) => handleInputChange('endTime', e.target.value)}
                                    />
                                </div>
                            </div>
                            <div className="bg-gray-50 p-4 rounded-lg">
                                <div className="flex justify-between">
                                    <span>Duration: {formatDurationLabel()}</span>
                                    <span className="font-semibold">₹{totalAmount.toFixed(2)}</span>
                                </div>
                            </div>
                            {validationError && (
                                <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                                    <AlertCircle className="h-4 w-4 shrink-0" />
                                    <span>{validationError}</span>
                                </div>
                            )}
                            <Button
                                type="button"
                                onClick={handleNextStep}
                                className="w-full bg-rose-600 hover:bg-rose-500 text-white"
                                disabled={!bookingData.startDate || !bookingData.endDate}
                            >
                                Continue to Payment
                            </Button>
                        </div>
                    )}

                    {/* Step 2: Review & Pay with Razorpay */}
                    {step === 2 && (
                        <div className="space-y-4">
                            <h3 className="text-lg font-semibold">Review &amp; Pay Securely</h3>
                            <div className="bg-slate-50 border border-slate-200 p-4 rounded-lg space-y-3">
                                <div className="flex justify-between text-sm">
                                    <span className="text-slate-600">E-bike</span>
                                    <span className="font-medium text-slate-900">{bikeTitle}</span>
                                </div>
                                <div className="flex justify-between text-sm">
                                    <span className="text-slate-600">Schedule</span>
                                    <span className="text-slate-900">
                                        {bookingData.startDate} {bookingData.startTime} → {bookingData.endDate}{' '}
                                        {bookingData.endTime}
                                    </span>
                                </div>
                                <hr />
                                <div className="flex justify-between font-semibold text-lg">
                                    <span>Rental payable now</span>
                                    <span>₹{totalAmount.toFixed(2)}</span>
                                </div>
                            </div>

                            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
                                <ShieldCheck className="h-4 w-4 shrink-0" />
                                <span>
                                    Secured by Razorpay Checkout (UPI, Cards, Netbanking, Wallets). Payment signature is
                                    verified on the server.
                                </span>
                            </div>

                            <div className="flex gap-2">
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setStep(1)}
                                    disabled={isProcessing}
                                >
                                    Back
                                </Button>
                                <Button
                                    onClick={handlePayAndConfirm}
                                    className="flex-1 bg-rose-600 hover:bg-rose-500 text-white"
                                    disabled={isProcessing}
                                >
                                    {isProcessing ? (
                                        <>
                                            <Loader className="h-4 w-4 mr-2 animate-spin" />
                                            Opening Razorpay...
                                        </>
                                    ) : (
                                        `Pay ₹${totalAmount.toFixed(2)} with Razorpay`
                                    )}
                                </Button>
                            </div>
                        </div>
                    )}

                    {/* Step 3: Confirmation */}
                    {step === 3 && (
                        <div className="text-center space-y-4">
                            <CheckCircle className="h-16 w-16 text-emerald-500 mx-auto" />
                            <h3 className="text-xl font-semibold text-emerald-700">Booking &amp; Payment Confirmed!</h3>
                            <p className="text-slate-600 text-sm">
                                Your payment has been verified and your booking request has been submitted.
                            </p>
                            <div className="bg-emerald-50 border border-emerald-200 p-4 rounded-lg space-y-1">
                                <p className="text-sm font-medium text-emerald-800">Booking ID: #{bookingId}</p>
                                {paymentId && (
                                    <p className="text-xs text-emerald-700">Razorpay Payment ID: {paymentId}</p>
                                )}
                            </div>
                            <Button onClick={onClose} className="w-full bg-rose-600 hover:bg-rose-500 text-white">
                                Done
                            </Button>
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
};

export default BookingProcess;
