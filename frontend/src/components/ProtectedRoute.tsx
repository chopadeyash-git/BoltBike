import { ReactNode } from 'react';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { Loader, ShieldAlert } from 'lucide-react';
import { useUser } from '@/hooks/auth/useAuth';
import { UserRole } from '@/lib/types/auth';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';

interface ProtectedRouteProps {
    children: ReactNode;
    allowedRoles?: UserRole[];
}

export const getPortalRouteForRole = (role?: UserRole): string => {
    switch (role) {
        case 'superadmin':
            return '/superadmin';
        case 'admin':
            return '/admin';
        default:
            return '/customer';
    }
};

const ProtectedRoute = ({ children, allowedRoles }: ProtectedRouteProps) => {
    const { data: user, isLoading, error } = useUser();
    const location = useLocation();

    if (isLoading) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="text-center">
                    <Loader className="h-8 w-8 animate-spin mx-auto mb-4 text-gray-600" />
                    <p className="text-gray-600">Checking authentication...</p>
                </div>
            </div>
        );
    }

    if (error || !user) {
        return <Navigate to="/login" state={{ from: location }} replace />;
    }

    if (allowedRoles && !allowedRoles.includes(user.role)) {
        const portalRoute = getPortalRouteForRole(user.role);
        return (
            <div className="min-h-screen flex items-center justify-center bg-slate-50 p-4">
                <Card className="max-w-md w-full p-8 text-center space-y-4">
                    <div className="mx-auto w-14 h-14 rounded-full bg-rose-100 flex items-center justify-center">
                        <ShieldAlert className="h-7 w-7 text-rose-600" />
                    </div>
                    <h1 className="text-2xl font-bold text-slate-900">Access Restricted</h1>
                    <p className="text-sm text-slate-600">
                        Your current account role (<span className="font-semibold capitalize">{user.role}</span>) does
                        not have permission to view this page.
                    </p>
                    <div className="flex flex-col sm:flex-row gap-2 justify-center pt-2">
                        <Button asChild className="bg-rose-600 hover:bg-rose-500 text-white">
                            <Link to={portalRoute}>Go to My Portal</Link>
                        </Button>
                        <Button asChild variant="outline">
                            <Link to="/">Back to Home</Link>
                        </Button>
                    </div>
                </Card>
            </div>
        );
    }

    return <>{children}</>;
};

export default ProtectedRoute;
