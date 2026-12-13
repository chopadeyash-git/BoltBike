import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, useLocation } from 'react-router-dom';
import {
    LoginCredentials,
    SignupCredentials,
    AuthResponse,
    User,
    UserRole,
    PasswordResetRequest,
    PasswordResetConfirm,
} from '@/lib/types/auth';
import { APIResponse } from '@/lib/types/api';
import { useAuthToken } from '../useAuthToken';
import { API_BASE_URL } from '@/lib/utils/apiRequest';

const API_URL = `${API_BASE_URL}/users`;

// Helper function to get auth headers
const getAuthHeaders = () => {
    const token = localStorage.getItem('token');
    return {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
};

const useCompleteAuthSuccess = () => {
    const navigate = useNavigate();
    const location = useLocation();
    const queryClient = useQueryClient();
    const { setAuthToken } = useAuthToken();

    return (data: AuthResponse) => {
        setAuthToken(data.data.access);
        localStorage.setItem('refreshToken', data.data.refresh);
        queryClient.invalidateQueries({ queryKey: ['user'] });

        const roleRoute =
            data.data.role === 'superadmin'
                ? '/superadmin'
                : data.data.role === 'admin'
                  ? '/admin'
                  : '/';
        const from = location.state?.from?.pathname || roleRoute;
        navigate(from, { replace: true });
    };
};

// Login mutation
export const useLogin = () => {
    const onAuthSuccess = useCompleteAuthSuccess();

    return useMutation({
        mutationFn: async (credentials: LoginCredentials) => {
            const response = await fetch(`${API_URL}/auth/token/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(credentials),
            });

            const responseData: AuthResponse = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || responseData.detail || 'Login failed';
                throw new Error(errorMessage);
            }

            // Handle custom response format
            if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
                if (!responseData.success) {
                    throw new Error(responseData.message || 'Login failed');
                }
                return responseData;
            }

            return responseData;
        },
        onSuccess: onAuthSuccess,
    });
};

// Google OAuth login/signup mutation
export const useGoogleAuth = () => {
    const onAuthSuccess = useCompleteAuthSuccess();

    return useMutation({
        mutationFn: async (payload: {
            id_token?: string;
            access_token?: string;
            role?: UserRole;
            mode?: 'login' | 'signup';
        }) => {
            const response = await fetch(`${API_URL}/auth/google/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            const responseData: AuthResponse = await response.json();

            if (!response.ok || (Object.prototype.hasOwnProperty.call(responseData, 'success') && !responseData.success)) {
                const errorMessage = responseData.message || responseData.detail || 'Google authentication failed';
                throw new Error(errorMessage);
            }

            return responseData;
        },
        onSuccess: onAuthSuccess,
    });
};

// Signup mutation
export const useSignup = () => {
    const location = useLocation();
    const navigate = useNavigate();

    return useMutation({
        mutationFn: async (credentials: SignupCredentials) => {
            const response = await fetch(`${API_URL}/auth/signup/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(credentials),
            });

            const responseData: APIResponse<User> = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || responseData.detail || 'Signup failed';
                throw new Error(errorMessage);
            }

            // Handle custom response format
            if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
                if (!responseData.success) {
                    throw new Error(responseData.message || 'Signup failed');
                }
                return responseData.data;
            }

            return responseData as unknown as User;
        },
        onSuccess: () => {
            navigate('/login', { state: location.state });
        },
    });
};

// Get current user
export const useUser = () => {
    const { hasToken, token } = useAuthToken();

    return useQuery({
        queryKey: ['user'], // Stable query key
        queryFn: async () => {
            // Double-check token exists before making the request
            if (!token) {
                throw new Error('No authentication token available');
            }

            const response = await fetch(`${API_URL}/me/`, {
                headers: getAuthHeaders(),
            });

            const responseData: APIResponse<User> = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || 'Failed to fetch user';
                throw new Error(errorMessage);
            }

            // Handle custom response format
            if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
                if (!responseData.success) {
                    throw new Error(responseData.message || 'Failed to fetch user');
                }
                return responseData.data as User;
            }

            return responseData as unknown as User;
        },
        enabled: hasToken && !!token, // Double-check both conditions
        staleTime: 1000 * 60 * 10, // 10 minutes - user data rarely changes
        gcTime: 1000 * 60 * 30, // 30 minutes - keep in cache longer
        refetchOnMount: false, // Don't refetch on every component mount
        refetchOnWindowFocus: false, // Don't refetch when window gains focus
        refetchOnReconnect: false, // Don't refetch on network reconnect
        retry: false, // Don't retry failed requests (auth errors)
        networkMode: 'online', // Only run when online
        notifyOnChangeProps: ['data', 'error'], // Only notify when data or error changes
    });
};

// Password reset request mutation
export const usePasswordResetRequest = () => {
    return useMutation({
        mutationFn: async (data: PasswordResetRequest) => {
            const response = await fetch(`${API_URL}/auth/password-reset/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data),
            });

            const responseData: APIResponse<null> = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || 'Password reset request failed';
                throw new Error(errorMessage);
            }

            return responseData;
        },
    });
};

// Password reset confirm mutation
export const usePasswordResetConfirm = () => {
    const navigate = useNavigate();

    return useMutation({
        mutationFn: async ({ uid, token, ...data }: PasswordResetConfirm & { uid: string; token: string }) => {
            const response = await fetch(`${API_URL}/auth/password-reset-confirm/${uid}/${token}/`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data),
            });

            const responseData: APIResponse<null> = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || 'Password reset failed';
                throw new Error(errorMessage);
            }

            return responseData;
        },
        onSuccess: () => {
            navigate('/login');
        },
    });
};

// Update user profile mutation
export const useUpdateUser = () => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async (data: Partial<User>) => {
            const response = await fetch(`${API_URL}/me/`, {
                method: 'PUT',
                headers: getAuthHeaders(),
                body: JSON.stringify(data),
            });

            const responseData: APIResponse<User> = await response.json();

            if (!response.ok) {
                const errorMessage = responseData.message || 'Profile update failed';
                throw new Error(errorMessage);
            }

            // Handle custom response format
            if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
                if (!responseData.success) {
                    throw new Error(responseData.message || 'Profile update failed');
                }
                return responseData.data as User;
            }

            return responseData as unknown as User;
        },
        onSuccess: (updatedUser) => {
            // Update the user data in the cache
            queryClient.setQueryData(['user'], updatedUser);
            // Also invalidate to ensure fresh data
            queryClient.invalidateQueries({ queryKey: ['user'] });
        },
    });
};

// Logout function
export const useLogout = () => {
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const { removeAuthToken } = useAuthToken();

    return () => {
        removeAuthToken();
        queryClient.clear();
        navigate('/login');
    };
};
