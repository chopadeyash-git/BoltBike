import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { API_BASE_URL, apiRequest, getAuthToken } from '@/lib/utils/apiRequest';

export function usePanel<T>(path: string, interval = 0) {
    return useQuery<T>({
        queryKey: ['rental-tools', path],
        queryFn: () => apiRequest<T>('/bookings/' + path),
        refetchInterval: interval || false,
        gcTime: 0,
        retry: false,
    });
}

export function useAction() {
    const client = useQueryClient();
    const [busy, setBusy] = useState(false);
    async function run(task: () => Promise<unknown>) {
        setBusy(true);
        try {
            await task();
            await client.invalidateQueries({ queryKey: ['rental-tools'] });
        } catch (error) {
            toast.error(error instanceof Error ? error.message : 'Action failed. Try again.');
        } finally {
            setBusy(false);
        }
    }
    return { busy, run };
}

export async function privateFile(path: string, body?: FormData) {
    const response = await fetch(API_BASE_URL + '/bookings/' + path, {
        headers: { Authorization: 'Bearer ' + getAuthToken() },
        method: body ? 'POST' : 'GET', body, cache: 'no-store',
    });
    if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || 'Could not access file.');
    }
    return response.blob();
}

