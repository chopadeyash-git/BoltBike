import { BoundaryHistory } from '@/components/Boundary';
import { useState } from 'react';
import {
    ShieldCheck,
    Users,
    Bike as BikeIcon,
    Calendar,
    DollarSign,
    Check,
    X,
    Wrench,
    Search,
    Loader,
    Eye,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import Header from '@/components/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import {
    Dialog,
    DialogContent,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from '@/components/ui/dialog';
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from '@/components/ui/select';
import { ApprovalStatusBadge } from '@/components/ApprovalStatusBadge';
import {
    useAdminOverview,
    useVehicleRequests,
    useApproveBike,
    useRejectBike,
    useAdminUsers,
    useUpdateUserRole,
    useAdminBookings,
    useAdminMaintenanceTickets,
    useUpdateMaintenanceTicket,
} from '@/hooks/useAdmin';
import { useUser } from '@/hooks/auth/useAuth';
import { Bike, BikeApprovalStatus } from '@/lib/types/bike';
import { UserRole } from '@/lib/types/auth';
import { getBikeTypeLabel } from '@/lib/constants/bike';

const SuperadminDashboard = () => {
    const { data: currentUser } = useUser();
    const [approvalFilter, setApprovalFilter] = useState<BikeApprovalStatus | 'all'>('pending');
    const [bikeSearch, setBikeSearch] = useState('');
    const [roleFilter, setRoleFilter] = useState<UserRole | 'all'>('all');
    const [userSearch, setUserSearch] = useState('');

    const [rejectModalBike, setRejectModalBike] = useState<Bike | null>(null);
    const [rejectionReason, setRejectionReason] = useState('');

    const { data: overviewResp } = useAdminOverview();
    const { data: requestsResp, isLoading: requestsLoading } = useVehicleRequests(approvalFilter, bikeSearch);
    const { data: usersResp, isLoading: usersLoading } = useAdminUsers(roleFilter, userSearch);
    const { data: bookingsResp, isLoading: bookingsLoading } = useAdminBookings();
    const { data: maintenanceResp, isLoading: maintenanceLoading } = useAdminMaintenanceTickets();

    const approveBike = useApproveBike();
    const rejectBike = useRejectBike();
    const updateUserRole = useUpdateUserRole();
    const updateMaintenance = useUpdateMaintenanceTicket();

    const overview = overviewResp?.data;
    const vehicleRequests = requestsResp?.data || [];
    const users = usersResp?.data || [];
    const bookings = bookingsResp?.data?.results || [];
    const maintenanceTickets = maintenanceResp?.data || [];

    const handleConfirmReject = async () => {
        if (!rejectModalBike || !rejectionReason.trim()) return;
        await rejectBike.mutateAsync({ bikeId: rejectModalBike.id, reason: rejectionReason.trim() });
        setRejectModalBike(null);
        setRejectionReason('');
    };

    return (
        <div className="min-h-screen bg-slate-50">
            <Header />

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
                {/* Banner */}
                <div className="rounded-2xl bg-slate-950 text-white p-6 sm:p-8 flex flex-col md:flex-row md:items-center md:justify-between gap-4 border border-slate-800">
                    <div className="space-y-1">
                        <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-rose-400">
                            <ShieldCheck className="h-4 w-4" />
                            Superadmin Control Center
                        </div>
                        <h1 className="text-2xl sm:text-3xl font-bold">Vehicle Approvals &amp; System Governance</h1>
                        <p className="text-sm text-slate-300">
                            Every user-submitted vehicle stays protected in pending state until you review and approve
                            it.
                        </p>
                    </div>
                    <div className="flex gap-2">
                        <Button asChild className="bg-rose-600 hover:bg-rose-500 text-white">
                            <Link to="/bikes">Live Marketplace</Link>
                        </Button>
                    </div>
                </div>

                {/* KPI Cards */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Pending Approvals</p>
                                <p className="text-3xl font-bold text-amber-600 mt-1">
                                    {overview?.bikes.pending ?? 0}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-amber-100 text-amber-700">
                                <BikeIcon className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Approved Live Bikes</p>
                                <p className="text-3xl font-bold text-emerald-600 mt-1">
                                    {overview?.bikes.approved ?? 0}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-emerald-100 text-emerald-700">
                                <Check className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Total Users</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">{overview?.users.total ?? 0}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-blue-100 text-blue-700">
                                <Users className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Completed Revenue</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">
                                    ${(overview?.bookings.revenue ?? 0).toFixed(2)}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-rose-100 text-rose-700">
                                <DollarSign className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                </div>

                {/* Main Tabs */}
                <BoundaryHistory />
                <Tabs defaultValue="approvals" className="space-y-6">
                    <TabsList className="bg-white border border-slate-200 p-1">
                        <TabsTrigger value="approvals">
                            Vehicle Requests ({overview?.bikes.pending ?? 0} pending)
                        </TabsTrigger>
                        <TabsTrigger value="users">Users &amp; Roles</TabsTrigger>
                        <TabsTrigger value="bookings">Bookings ({overview?.bookings.total ?? 0})</TabsTrigger>
                        <TabsTrigger value="maintenance">
                            Maintenance ({overview?.maintenance.open ?? 0} open)
                        </TabsTrigger>
                    </TabsList>

                    {/* Vehicle Approvals Tab */}
                    <TabsContent value="approvals" className="space-y-4">
                        <Card>
                            <CardHeader className="pb-4">
                                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                    <CardTitle>Vehicle Submission Queue</CardTitle>
                                    <div className="flex flex-wrap items-center gap-2">
                                        <div className="relative">
                                            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                                            <Input
                                                placeholder="Search title, city, owner..."
                                                className="pl-9 w-64"
                                                value={bikeSearch}
                                                onChange={(e) => setBikeSearch(e.target.value)}
                                            />
                                        </div>
                                        {(['pending', 'approved', 'rejected', 'all'] as const).map((statusKey) => (
                                            <Button
                                                key={statusKey}
                                                size="sm"
                                                variant={approvalFilter === statusKey ? 'default' : 'outline'}
                                                className={
                                                    approvalFilter === statusKey
                                                        ? 'bg-rose-600 hover:bg-rose-500 text-white'
                                                        : ''
                                                }
                                                onClick={() => setApprovalFilter(statusKey)}
                                            >
                                                {statusKey.charAt(0).toUpperCase() + statusKey.slice(1)}
                                            </Button>
                                        ))}
                                    </div>
                                </div>
                            </CardHeader>
                            <CardContent>
                                {requestsLoading ? (
                                    <div className="py-12 flex justify-center items-center text-slate-500">
                                        <Loader className="h-6 w-6 animate-spin mr-2" />
                                        Loading vehicle requests...
                                    </div>
                                ) : vehicleRequests.length === 0 ? (
                                    <div className="py-12 text-center text-slate-500">
                                        No vehicle requests found for "{approvalFilter}".
                                    </div>
                                ) : (
                                    <div className="space-y-4">
                                        {vehicleRequests.map((bike) => (
                                            <div
                                                key={bike.id}
                                                className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 p-4 rounded-xl border border-slate-200 bg-white"
                                            >
                                                <div className="flex items-start gap-4">
                                                    <img
                                                        src={
                                                            bike.images.find((img) => img.is_primary)?.image_url ||
                                                            bike.images[0]?.image_url ||
                                                            '/placeholder.svg'
                                                        }
                                                        alt={bike.title}
                                                        className="w-24 h-20 rounded-lg object-cover bg-slate-100 shrink-0"
                                                    />
                                                    <div className="space-y-1">
                                                        <div className="flex flex-wrap items-center gap-2">
                                                            <h3 className="font-semibold text-slate-900">
                                                                {bike.title}
                                                            </h3>
                                                            <ApprovalStatusBadge status={bike.approval_status} />
                                                            <Badge variant="outline">
                                                                {getBikeTypeLabel(bike.bike_type)}
                                                            </Badge>
                                                        </div>
                                                        <p className="text-sm text-slate-600">
                                                            {bike.location} • ${bike.daily_rate}/day •{' '}
                                                            {bike.battery_range}km range • {bike.max_speed}km/h
                                                        </p>
                                                        <p className="text-xs text-slate-500">
                                                            Submitted by{' '}
                                                            <span className="font-medium text-slate-700">
                                                                {bike.owner.first_name} {bike.owner.last_name}
                                                            </span>{' '}
                                                            ({bike.owner.email})
                                                        </p>
                                                        {bike.approval_status === 'rejected' && bike.rejection_reason && (
                                                            <p className="text-xs text-rose-600 font-medium">
                                                                Rejection reason: {bike.rejection_reason}
                                                            </p>
                                                        )}
                                                    </div>
                                                </div>

                                                <div className="flex flex-wrap items-center gap-2 shrink-0">
                                                    <Button asChild size="sm" variant="outline">
                                                        <Link to={`/bikes/${bike.id}`}>
                                                            <Eye className="h-4 w-4 mr-1" />
                                                            Inspect
                                                        </Link>
                                                    </Button>
                                                    {bike.approval_status !== 'approved' && (
                                                        <Button
                                                            size="sm"
                                                            className="bg-emerald-600 hover:bg-emerald-500 text-white"
                                                            disabled={approveBike.isPending}
                                                            onClick={() => approveBike.mutate(bike.id)}
                                                        >
                                                            <Check className="h-4 w-4 mr-1" />
                                                            Approve
                                                        </Button>
                                                    )}
                                                    {bike.approval_status !== 'rejected' && (
                                                        <Button
                                                            size="sm"
                                                            variant="destructive"
                                                            disabled={rejectBike.isPending}
                                                            onClick={() => {
                                                                setRejectModalBike(bike);
                                                                setRejectionReason('');
                                                            }}
                                                        >
                                                            <X className="h-4 w-4 mr-1" />
                                                            Reject
                                                        </Button>
                                                    )}
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>

                    {/* Users & Roles Tab */}
                    <TabsContent value="users">
                        <Card>
                            <CardHeader>
                                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                    <CardTitle>User &amp; Role Management</CardTitle>
                                    <div className="flex flex-wrap gap-2">
                                        <Input
                                            placeholder="Search name or email..."
                                            className="w-60"
                                            value={userSearch}
                                            onChange={(e) => setUserSearch(e.target.value)}
                                        />
                                        <Select
                                            value={roleFilter}
                                            onValueChange={(val) => setRoleFilter(val as UserRole | 'all')}
                                        >
                                            <SelectTrigger className="w-40">
                                                <SelectValue placeholder="Filter role" />
                                            </SelectTrigger>
                                            <SelectContent>
                                                <SelectItem value="all">All Roles</SelectItem>
                                                <SelectItem value="superadmin">Superadmin</SelectItem>
                                                <SelectItem value="admin">Admin</SelectItem>
                                                <SelectItem value="customer">Customer</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    </div>
                                </div>
                            </CardHeader>
                            <CardContent>
                                {usersLoading ? (
                                    <div className="py-10 text-center text-slate-500">Loading users...</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {users.map((u) => {
                                            const isSelf = u.id === currentUser?.id;
                                            return (
                                                <div
                                                    key={u.id}
                                                    className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                                                >
                                                    <div>
                                                        <div className="flex items-center gap-2">
                                                            <span className="font-semibold text-slate-900">
                                                                {u.first_name} {u.last_name}
                                                            </span>
                                                            <Badge
                                                                variant={
                                                                    u.role === 'superadmin'
                                                                        ? 'default'
                                                                        : u.role === 'admin'
                                                                          ? 'secondary'
                                                                          : 'outline'
                                                                }
                                                            >
                                                                {u.role}
                                                            </Badge>
                                                            {u.is_active === false && (
                                                                <Badge variant="destructive">Suspended</Badge>
                                                            )}
                                                            {isSelf && <Badge variant="outline">You</Badge>}
                                                        </div>
                                                        <p className="text-sm text-slate-600">{u.email}</p>
                                                    </div>

                                                    <div className="flex items-center gap-2">
                                                        <Select
                                                            value={u.role}
                                                            disabled={isSelf || updateUserRole.isPending}
                                                            onValueChange={(newRole) =>
                                                                updateUserRole.mutate({
                                                                    userId: u.id,
                                                                    role: newRole as UserRole,
                                                                })
                                                            }
                                                        >
                                                            <SelectTrigger className="w-36">
                                                                <SelectValue />
                                                            </SelectTrigger>
                                                            <SelectContent>
                                                                <SelectItem value="customer">Customer</SelectItem>
                                                                <SelectItem value="admin">Admin</SelectItem>
                                                                {u.role === 'superadmin' && (
                                                                    <SelectItem value="superadmin">Superadmin</SelectItem>
                                                                )}
                                                            </SelectContent>
                                                        </Select>
                                                        <Button
                                                            size="sm"
                                                            variant={u.is_active === false ? 'default' : 'outline'}
                                                            disabled={isSelf || updateUserRole.isPending}
                                                            onClick={() =>
                                                                updateUserRole.mutate({
                                                                    userId: u.id,
                                                                    is_active: u.is_active === false,
                                                                })
                                                            }
                                                        >
                                                            {u.is_active === false ? 'Activate' : 'Suspend'}
                                                        </Button>
                                                    </div>
                                                </div>
                                            );
                                        })}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>

                    {/* Bookings Tab */}
                    <TabsContent value="bookings">
                        <Card>
                            <CardHeader>
                                <CardTitle className="flex items-center gap-2">
                                    <Calendar className="h-5 w-5 text-rose-500" />
                                    All Platform Bookings
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                {bookingsLoading ? (
                                    <div className="py-10 text-center text-slate-500">Loading bookings...</div>
                                ) : bookings.length === 0 ? (
                                    <div className="py-10 text-center text-slate-500">No bookings recorded yet.</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {bookings.map((booking) => (
                                            <div
                                                key={booking.id}
                                                className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                                            >
                                                <div>
                                                    <p className="font-semibold text-slate-900">
                                                        {booking.bike.title}
                                                    </p>
                                                    <p className="text-sm text-slate-600">
                                                        Renter: {booking.renter.first_name} {booking.renter.last_name}{' '}
                                                        ({booking.renter.email})
                                                    </p>
                                                    <p className="text-xs text-slate-500">
                                                        {new Date(booking.start_time).toLocaleString()} →{' '}
                                                        {new Date(booking.end_time).toLocaleString()}
                                                    </p>
                                                </div>
                                                <div className="flex items-center gap-3">
                                                    <Badge variant="outline" className="capitalize">
                                                        {booking.status}
                                                    </Badge>
                                                    <span className="font-bold text-slate-900">
                                                        ${booking.total_price}
                                                    </span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>

                    {/* Maintenance Tab */}
                    <TabsContent value="maintenance">
                        <Card>
                            <CardHeader>
                                <CardTitle className="flex items-center gap-2">
                                    <Wrench className="h-5 w-5 text-rose-500" />
                                    Maintenance Tickets
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                {maintenanceLoading ? (
                                    <div className="py-10 text-center text-slate-500">Loading tickets...</div>
                                ) : maintenanceTickets.length === 0 ? (
                                    <div className="py-10 text-center text-slate-500">No maintenance tickets.</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {maintenanceTickets.map((ticket) => (
                                            <div
                                                key={ticket.id}
                                                className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                                            >
                                                <div>
                                                    <p className="font-semibold text-slate-900">{ticket.bike.title}</p>
                                                    <p className="text-sm text-slate-600">{ticket.description}</p>
                                                    <p className="text-xs text-slate-500">
                                                        Reported by {ticket.reported_by.email}
                                                    </p>
                                                </div>
                                                <Select
                                                    value={ticket.status}
                                                    disabled={updateMaintenance.isPending}
                                                    onValueChange={(val) =>
                                                        updateMaintenance.mutate({
                                                            ticketId: ticket.id,
                                                            status: val as 'open' | 'in_progress' | 'resolved',
                                                        })
                                                    }
                                                >
                                                    <SelectTrigger className="w-40">
                                                        <SelectValue />
                                                    </SelectTrigger>
                                                    <SelectContent>
                                                        <SelectItem value="open">Open</SelectItem>
                                                        <SelectItem value="in_progress">In Progress</SelectItem>
                                                        <SelectItem value="resolved">Resolved</SelectItem>
                                                    </SelectContent>
                                                </Select>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>
                </Tabs>
            </div>

            {/* Rejection Reason Modal */}
            <Dialog open={!!rejectModalBike} onOpenChange={(open) => !open && setRejectModalBike(null)}>
                <DialogContent>
                    <DialogHeader>
                        <DialogTitle>Reject Vehicle Request</DialogTitle>
                    </DialogHeader>
                    <div className="space-y-3 py-2">
                        <p className="text-sm text-slate-600">
                            Provide a clear reason for rejecting{' '}
                            <span className="font-semibold text-slate-900">{rejectModalBike?.title}</span> so the owner
                            can fix and resubmit.
                        </p>
                        <Textarea
                            placeholder="e.g., Missing front photo or unrealistic battery range specifications..."
                            rows={4}
                            value={rejectionReason}
                            onChange={(e) => setRejectionReason(e.target.value)}
                        />
                    </div>
                    <DialogFooter>
                        <Button variant="outline" onClick={() => setRejectModalBike(null)}>
                            Cancel
                        </Button>
                        <Button
                            variant="destructive"
                            disabled={!rejectionReason.trim() || rejectBike.isPending}
                            onClick={handleConfirmReject}
                        >
                            {rejectBike.isPending ? 'Rejecting...' : 'Confirm Rejection'}
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </div>
    );
};

export default SuperadminDashboard;
