export type UserRole = 'superadmin' | 'admin' | 'customer';

export interface LoginCredentials {
    email: string;
    password: string;
    role?: UserRole;
}

export interface SignupCredentials {
    email: string;
    password: string;
    password2: string;
    first_name: string;
    last_name: string;
    role?: 'customer' | 'admin';
}

import { APIResponse } from './api';

export interface AuthTokenData {
    access: string;
    refresh: string;
    role?: UserRole;
}

export interface AuthResponse extends APIResponse<AuthTokenData> {}

export interface User {
    id: number;
    email: string;
    first_name: string;
    last_name: string;
    phone?: string;
    profile_photo?: string;
    role: UserRole;
    is_superuser: boolean;
    is_staff: boolean;
    is_owner?: boolean;
    is_renter?: boolean;
    is_active?: boolean;
    date_joined?: string;
    created_at?: string;
    updated_at?: string;
}

export interface PasswordResetRequest {
    email: string;
}

export interface PasswordResetConfirm {
    new_password: string;
    new_password_confirm: string;
}
