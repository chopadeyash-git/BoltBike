import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { apiRequest } from '@/lib/utils/apiRequest';
import { APIResponse, PaginatedAPIResponse } from '@/lib/types/api';
import { Bike, BikeApprovalStatus, MaintenanceTicket } from '@/lib/types/bike';
import { Booking } from '@/lib/types/booking';
import { User, UserRole } from '@/lib/types/auth';
import { bikeKeys } from './useBikes';

export interface AdminOverviewStats {
    users: {
        total: number;
        superadmins: number;
        admins: number;
        customers: number;
        active: number;
    };
    bikes: {
        total: number;
        pending: number;
        approved: number;
        rejected: number;
    };
    bookings: {
        total: number;
        requested: number;
        active: number;
        completed: number;
        revenue: number;
    };
    maintenance: {
        total: number;
        open: number;
        in_progress: number;
    };
}

export const adminKeys = {
    overview: ['admin', 'overview'] as const,
    requests: (status?: string, search?: string) => ['admin', 'bike-requests', status || 'all', search || ''] as const,
    users: (role?: string, search?: string) => ['admin', 'users', role || 'all', search || ''] as const,
    bookings: ['admin', 'bookings'] as const,
    maintenance: ['admin', 'maintenance'] as const,
};

export const useAdminOverview = () => {
    return useQuery<APIResponse<AdminOverviewStats>>({
        queryKey: adminKeys.overview,
        queryFn: () => apiRequest<APIResponse<AdminOverviewStats>>('/admin/overview/'),
    });
};

export const useVehicleRequests = (approvalStatus: BikeApprovalStatus | 'all' = 'all', search = '') => {
    return useQuery<APIResponse<Bike[]>>({
        queryKey: adminKeys.requests(approvalStatus, search),
        queryFn: () => {
            const params = new URLSearchParams();
            if (approvalStatus && approvalStatus !== 'all') params.set('approval_status', approvalStatus);
            if (search.trim()) params.set('search', search.trim());
            const qs = params.toString();
            return apiRequest<APIResponse<Bike[]>>(`/bikes/admin/requests/${qs ? `?${qs}` : ''}`);
        },
    });
};

export const useApproveBike = () => {
    const queryClient = useQueryClient();

    return useMutation<APIResponse<Bike>, Error, number>({
        mutationFn: (bikeId: number) =>
            apiRequest<APIResponse<Bike>>(`/bikes/${bikeId}/approve/`, {
                method: 'POST',
            }),
        onSuccess: (response) => {
            toast.success(response.message || 'Vehicle approved and published.');
            queryClient.invalidateQueries({ queryKey: ['admin'] });
            queryClient.invalidateQueries({ queryKey: bikeKeys.all });
        },
        onError: (error) => {
            toast.error(error.message || 'Failed to approve vehicle.');
        },
    });
};

export const useRejectBike = () => {
    const queryClient = useQueryClient();

    return useMutation<APIResponse<Bike>, Error, { bikeId: number; reason: string }>({
        mutationFn: ({ bikeId, reason }) =>
            apiRequest<APIResponse<Bike>>(`/bikes/${bikeId}/reject/`, {
                method: 'POST',
                body: JSON.stringify({ reason }),
            }),
        onSuccess: (response) => {
            toast.success(response.message || 'Vehicle request rejected.');
            queryClient.invalidateQueries({ queryKey: ['admin'] });
            queryClient.invalidateQueries({ queryKey: bikeKeys.all });
        },
        onError: (error) => {
            toast.error(error.message || 'Failed to reject vehicle.');
        },
    });
};

export const useAdminUsers = (role: UserRole | 'all' = 'all', search = '') => {
    return useQuery<APIResponse<User[]>>({
        queryKey: adminKeys.users(role, search),
        queryFn: () => {
            const params = new URLSearchParams();
            if (role && role !== 'all') params.set('role', role);
            if (search.trim()) params.set('search', search.trim());
            const qs = params.toString();
            return apiRequest<APIResponse<User[]>>(`/users/admin/users/${qs ? `?${qs}` : ''}`);
        },
    });
};

export const useUpdateUserRole = () => {
    const queryClient = useQueryClient();

    return useMutation<APIResponse<User>, Error, { userId: number; role?: UserRole; is_active?: boolean }>({
        mutationFn: ({ userId, ...payload }) =>
            apiRequest<APIResponse<User>>(`/users/admin/users/${userId}/role/`, {
                method: 'PATCH',
                body: JSON.stringify(payload),
            }),
        onSuccess: (response) => {
            toast.success(response.message || 'User updated.');
            queryClient.invalidateQueries({ queryKey: ['admin'] });
        },
        onError: (error) => {
            toast.error(error.message || 'Failed to update user.');
        },
    });
};

export const useAdminBookings = () => {
    return useQuery<PaginatedAPIResponse<Booking>>({
        queryKey: adminKeys.bookings,
        queryFn: () => apiRequest<PaginatedAPIResponse<Booking>>('/bookings/?role=all'),
    });
};

export const useAdminMaintenanceTickets = () => {
    return useQuery<APIResponse<MaintenanceTicket[]>>({
        queryKey: adminKeys.maintenance,
        queryFn: () => apiRequest<APIResponse<MaintenanceTicket[]>>('/bikes/admin/maintenance/'),
    });
};

export const useUpdateMaintenanceTicket = () => {
    const queryClient = useQueryClient();

    return useMutation<
        APIResponse<MaintenanceTicket>,
        Error,
        { ticketId: number; status: 'open' | 'in_progress' | 'resolved' }
    >({
        mutationFn: ({ ticketId, status }) =>
            apiRequest<APIResponse<MaintenanceTicket>>(`/bikes/admin/maintenance/${ticketId}/`, {
                method: 'PATCH',
                body: JSON.stringify({ status }),
            }),
        onSuccess: () => {
            toast.success('Maintenance ticket updated.');
            queryClient.invalidateQueries({ queryKey: ['admin'] });
        },
        onError: (error) => {
            toast.error(error.message || 'Failed to update maintenance ticket.');
        },
    });
};
