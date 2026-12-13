import { CheckCircle2, Clock, XCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { BikeApprovalStatus } from '@/lib/types/bike';

interface ApprovalStatusBadgeProps {
    status?: BikeApprovalStatus;
}

export const ApprovalStatusBadge = ({ status = 'pending' }: ApprovalStatusBadgeProps) => {
    switch (status) {
        case 'approved':
            return (
                <Badge className="bg-emerald-100 text-emerald-800 hover:bg-emerald-100 border border-emerald-200 gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Approved
                </Badge>
            );
        case 'rejected':
            return (
                <Badge className="bg-rose-100 text-rose-800 hover:bg-rose-100 border border-rose-200 gap-1">
                    <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    Rejected
                </Badge>
            );
        case 'pending':
        default:
            return (
                <Badge className="bg-amber-100 text-amber-800 hover:bg-amber-100 border border-amber-200 gap-1">
                    <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                    Pending Superadmin
                </Badge>
            );
    }
};
