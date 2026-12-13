import { APIResponse } from '../types/api';

export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';
export const API_BASE_URL = `${API_URL}/api/v1`;

// Helper function to get auth token from localStorage
export const getAuthToken = (): string | null => {
    return localStorage.getItem('token');
};

// Base fetch function with authentication
export const apiRequest = async <T = unknown>(
    url: string,
    options: RequestInit = {},
    baseUrl: string = API_BASE_URL,
): Promise<T> => {
    const token = getAuthToken();
    const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        ...(options.headers as Record<string, string>),
    };

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(`${baseUrl}${url}`, {
        ...options,
        headers,
    });

    const responseData: APIResponse<T> = await response.json().catch(() => ({}));

    if (!response.ok) {
        const errorsObj = responseData.errors;
        let firstFieldError: string | undefined;
        if (errorsObj && typeof errorsObj === 'object') {
            const firstVal = Object.values(errorsObj)[0];
            if (Array.isArray(firstVal) && firstVal.length > 0) {
                firstFieldError = String(firstVal[0]);
            } else if (typeof firstVal === 'string') {
                firstFieldError = firstVal;
            }
        }

        const errorMessage =
            firstFieldError ||
            responseData.message ||
            responseData.detail ||
            responseData.error ||
            `HTTP ${response.status}`;
        throw new Error(errorMessage);
    }

    return responseData as T;
};

// Helper function to build query string from filters
export const buildQueryString = (filters: object): string => {
    const params = new URLSearchParams();

    Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
            params.append(key, String(value));
        }
    });

    return params.toString();
};
