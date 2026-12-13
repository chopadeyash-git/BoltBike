import { useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { apiRequest } from '@/lib/utils/apiRequest';
import { APIResponse } from '@/lib/types/api';
import { bookingKeys } from './useBookings';
import { useUser } from './auth/useAuth';

interface RazorpayOrderResponse {
    payment_id: number;
    booking_id: number;
    order_id: string;
    amount: number;
    amount_paise: number;
    currency: string;
    key_id: string;
}

interface RazorpaySuccessPayload {
    razorpay_order_id: string;
    razorpay_payment_id: string;
    razorpay_signature: string;
}

declare global {
    interface Window {
        Razorpay?: new (options: Record<string, unknown>) => {
            open: () => void;
            on: (event: string, handler: (resp: { error?: { description?: string } }) => void) => void;
        };
    }
}

const loadRazorpayScript = (): Promise<boolean> => {
    if (window.Razorpay) return Promise.resolve(true);

    return new Promise((resolve) => {
        const existing = document.querySelector('script[src="https://checkout.razorpay.com/v1/checkout.js"]');
        if (existing) {
            existing.addEventListener('load', () => resolve(true));
            existing.addEventListener('error', () => resolve(false));
            return;
        }

        const script = document.createElement('script');
        script.src = 'https://checkout.razorpay.com/v1/checkout.js';
        script.async = true;
        script.onload = () => resolve(true);
        script.onerror = () => resolve(false);
        document.body.appendChild(script);
    });
};

export const useRazorpayPayment = () => {
    const queryClient = useQueryClient();
    const { data: user } = useUser();
    const [isPaying, setIsPaying] = useState(false);

    const payForBooking = async ({
        bookingId,
        bikeTitle,
        extraHours,
        deposit = false,
        onVerified,
    }: {
        bookingId: number;
        bikeTitle: string;
        extraHours?: number;
        deposit?: boolean;
        onVerified?: (razorpayPaymentId: string) => void;
    }) => {
        setIsPaying(true);
        try {
            const loaded = await loadRazorpayScript();
            if (!loaded || !window.Razorpay) {
                throw new Error('Failed to load Razorpay Checkout SDK.');
            }

            const extra = extraHours !== undefined;
            const endpoint = deposit ? '/payments/deposits/' + bookingId + '/' : '/bookings/' + bookingId + '/extra/';
            const orderResp = await apiRequest<APIResponse<RazorpayOrderResponse>>(extra || deposit ? endpoint : '/payments/create-order/', {
                method: 'POST',
                body: JSON.stringify(deposit ? { action: 'order' } : extra ? { hours: extraHours } : { booking_id: bookingId }),
            });

            const order = orderResp.data;
            if (!order?.order_id || !order?.key_id) {
                throw new Error('Invalid Razorpay order response from server.');
            }

            await new Promise<void>((resolve, reject) => {
                const RazorpayConstructor = window.Razorpay!;
                const rzp = new RazorpayConstructor({
                    key: order.key_id,
                    amount: order.amount_paise,
                    currency: order.currency,
                    name: 'eBikeRent',
                    description: `Booking #${bookingId} - ${bikeTitle}`,
                    order_id: order.order_id,
                    prefill: {
                        name: user ? `${user.first_name} ${user.last_name}`.trim() : '',
                        email: user?.email || '',
                        contact: user?.phone || '',
                    },
                    theme: {
                        color: '#e11d48',
                    },
                    handler: async (response: RazorpaySuccessPayload) => {
                        try {
                            const verified = await apiRequest<{ status?: string; message?: string; data?: { cancelled?: boolean } }>(extra || deposit ? endpoint : '/payments/verify/', {
                                method: 'POST',
                                body: JSON.stringify({
                                    action: deposit ? "verify" : undefined,
                                    booking_id: bookingId,
                                    razorpay_order_id: response.razorpay_order_id,
                                    razorpay_payment_id: response.razorpay_payment_id,
                                    razorpay_signature: response.razorpay_signature,
                                }),
                            });

                            queryClient.invalidateQueries({ queryKey: bookingKeys.all });
                            if (verified.status === 'review') throw new Error(verified.message || 'Payment requires review.');
                            if (verified.data?.cancelled) {
                                toast.info(verified.message);
                                resolve();
                                return;
                            }
                            toast.success(extra || deposit ? verified.message : 'Payment verified and booking confirmed!');
                            onVerified?.(response.razorpay_payment_id);
                            resolve();
                        } catch (err) {
                            reject(err);
                        }
                    },
                    modal: {
                        ondismiss: () => {
                            reject(new Error('Payment cancelled. You can complete payment anytime from My Bookings.'));
                        },
                    },
                });

                rzp.on('payment.failed', (failure) => {
                    reject(new Error(failure?.error?.description || 'Razorpay payment failed.'));
                });

                rzp.open();
            });
        } catch (err) {
            toast.error(err instanceof Error ? err.message : 'Payment could not be completed.');
            throw err;
        } finally {
            setIsPaying(false);
        }
    };

    return { payForBooking, isPaying };
};
