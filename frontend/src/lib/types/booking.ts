import { Bike } from './bike';
import { User } from './auth';

export interface Booking {
    id: number;
    renter: User;
    bike: Bike;
    cancellation?: {
        percent: number;
        amount: string;
        fee: string;
        status: string;
        refund_id?: string;
        history?: { time: string; label: string }[];
    } | null;
    deposit?: {
        amount: string;
        status: 'due' | 'pending' | 'held' | 'proposed' | 'refunding' | 'refunded' | 'retained' | 'failed';
        deduction: string;
        reason: string;
        revision: number;
        refund_id: string | null;
    };
    billing: {
        rate: string;
        extensions: string;
        overtime: string;
        settled: boolean;
        returned: string | null;
        pending: string[];
        review: boolean;
    };
    radius_km: number;
    early_start_requested: boolean;
    original_start_time: string | null;
    start_time: string; // ISO datetime string
    end_time: string; // ISO datetime string
    status: BookingStatus;
    total_price: string; // Decimal as string
    payment_status?: string;
    created_at: string; // ISO datetime string
    updated_at: string; // ISO datetime string
}

export type BookingStatus = 'requested' | 'approved' | 'active' | 'completed' | 'cancelled';

export interface CreateBookingData {
    bike_id: number;
    expected_deposit?: number;
    start_time: string; // ISO datetime string
    end_time: string; // ISO datetime string
}

export interface UpdateBookingStatusData {
    status: BookingStatus;
}

export interface BookingFilters {
    role?: 'renter' | 'owner';
    status?: BookingStatus;
    bike__id?: number;
    start_date?: string; // ISO date string
    end_date?: string; // ISO date string;
    ordering?: string;
    search?: string;
}
