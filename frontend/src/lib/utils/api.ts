import { APIResponse } from '@/lib/types/api';

// Helper function to handle API responses consistently
export const handleAPIResponse = <T>(responseData: unknown): T => {
    // Check if response follows our custom format
    if (responseData && typeof responseData === 'object' && 'success' in responseData && 'data' in responseData) {
        const response = responseData as APIResponse<T>;
        if (!response.success) {
            throw new Error(response.message || 'Request failed');
        }
        return response.data;
    }

    // Fallback for responses that don't follow our custom format yet
    return responseData as T;
};

// Helper function to handle API errors consistently
export const handleAPIError = (responseData: Pick<APIResponse, 'message' | 'detail' | 'error'>, defaultMessage: string): string => {
    return responseData.message || responseData.detail || responseData.error || defaultMessage;
};
