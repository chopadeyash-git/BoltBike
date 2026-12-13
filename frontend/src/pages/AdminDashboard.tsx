import { BoundaryHistory } from '@/components/Boundary';
import { useState } from 'react';
import { Shield, Users, Bike as BikeIcon, Calendar, Wrench, Lock, Eye, Loader } from 'lucide-react';
import { Link } from 'react-router-dom';
import Header from '@/components/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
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
    useAdminUsers,
    useAdminBookings,
    useAdminMaintenanceTickets,
    useUpdateMaintenanceTicket,
} from '@/hooks/useAdmin';
import { useUser } from '@/hooks/auth/useAuth';
import { BikeApprovalStatus } from '@/lib/types/bike';
import { getBikeTypeLabel } from '@/lib/constants/bike';

const AdminDashboard = () => {
    const { data: currentUser } = useUser();
    const [approvalFilter, setApprovalFilter] = useState<BikeApprovalStatus | 'all'>('all');
    const [bikeSearch, setBikeSearch] = useState('');

    const { data: overviewResp } = useAdminOverview();
    const { data: requestsResp, isLoading: requestsLoading } = useVehicleRequests(approvalFilter, bikeSearch);
    const { data: usersResp, isLoading: usersLoading } = useAdminUsers('all', '');
    const { data: bookingsResp, isLoading: bookingsLoading } = useAdminBookings();
    const { data: maintenanceResp, isLoading: maintenanceLoading } = useAdminMaintenanceTickets();
    const updateMaintenance = useUpdateMaintenanceTicket();

    const overview = overviewResp?.data;
    const vehicles = requestsResp?.data || [];
    const users = usersResp?.data || [];
    const bookings = bookingsResp?.data?.results || [];
    const maintenanceTickets = maintenanceResp?.data || [];

    return (
        <div className="min-h-screen bg-slate-50">
            <Header />

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
                {/* Banner */}
                <div className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-8 flex flex-col md:flex-row md:items-center md:justify-between gap-4 shadow-sm">
                    <div className="space-y-1">
                        <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-rose-600">
                            <Shield className="h-4 w-4" />
                            Admin Operations Console
                        </div>
                        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
                            Fleet Monitoring, Bookings &amp; Maintenance
                        </h1>
                        <p className="text-sm text-slate-600">
                            Manage maintenance tickets and monitor bookings. Vehicle approval and role changes are
                            protected for Superadmin only.
                        </p>
                    </div>
                    {currentUser?.role === 'superadmin' && (
                        <Button asChild className="bg-rose-600 hover:bg-rose-500 text-white">
                            <Link to="/superadmin">Open Superadmin Panel</Link>
                        </Button>
                    )}
                </div>

                {/* KPI Cards */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Total Vehicles</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">{overview?.bikes.total ?? 0}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-rose-100 text-rose-700">
                                <BikeIcon className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Awaiting Superadmin</p>
                                <p className="text-3xl font-bold text-amber-600 mt-1">
                                    {overview?.bikes.pending ?? 0}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-amber-100 text-amber-700">
                                <Lock className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Active Bookings</p>
                                <p className="text-3xl font-bold text-emerald-600 mt-1">
                                    {overview?.bookings.active ?? 0}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-emerald-100 text-emerald-700">
                                <Calendar className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Open Maintenance</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">
                                    {overview?.maintenance.open ?? 0}
                                </p>
                            </div>
                            <div className="p-3 rounded-xl bg-blue-100 text-blue-700">
                                <Wrench className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                </div>

                {/* Tabs */}
                <BoundaryHistory />
                <Tabs defaultValue="vehicles" className="space-y-6">
                    <TabsList className="bg-white border border-slate-200 p-1">
                        <TabsTrigger value="vehicles">Vehicles Overview</TabsTrigger>
                        <TabsTrigger value="bookings">Bookings ({overview?.bookings.total ?? 0})</TabsTrigger>
                        <TabsTrigger value="maintenance">Maintenance Tickets</TabsTrigger>
                        <TabsTrigger value="customers">User Directory ({overview?.users.total ?? 0})</TabsTrigger>
                    </TabsList>

                    {/* Vehicles (Read-Only Moderation) */}
                    <TabsContent value="vehicles">
                        <Card>
                            <CardHeader>
                                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                                    <div>
                                        <CardTitle>Submitted &amp; Listed Vehicles</CardTitle>
                                        <p className="text-xs text-slate-500 mt-1">
                                            Only Superadmin can approve or reject pending vehicles.
                                        </p>
                                    </div>
                                    <div className="flex flex-wrap gap-2">
                                        <Input
                                            placeholder="Search vehicles..."
                                            className="w-56"
                                            value={bikeSearch}
                                            onChange={(e) => setBikeSearch(e.target.value)}
                                        />
                                        {(['all', 'pending', 'approved', 'rejected'] as const).map((statusKey) => (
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
                                    <div className="py-10 flex justify-center text-slate-500">
                                        <Loader className="h-5 w-5 animate-spin mr-2" />
                                        Loading vehicles...
                                    </div>
                                ) : vehicles.length === 0 ? (
                                    <div className="py-10 text-center text-slate-500">No vehicles found.</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {vehicles.map((bike) => (
                                            <div
                                                key={bike.id}
                                                className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                                            >
                                                <div className="flex items-center gap-3">
                                                    <img
                                                        src={
                                                            bike.images.find((img) => img.is_primary)?.image_url ||
                                                            bike.images[0]?.image_url ||
                                                            '/placeholder.svg'
                                                        }
                                                        alt={bike.title}
                                                        className="w-16 h-14 rounded-lg object-cover bg-slate-100"
                                                    />
                                                    <div>
                                                        <div className="flex flex-wrap items-center gap-2">
                                                            <span className="font-semibold text-slate-900">
                                                                {bike.title}
                                                            </span>
                                                            <ApprovalStatusBadge status={bike.approval_status} />
                                                            <Badge variant="outline">
                                                                {getBikeTypeLabel(bike.bike_type)}
                                                            </Badge>
                                                        </div>
                                                        <p className="text-sm text-slate-600">
                                                            {bike.location} • ${bike.daily_rate}/day • Owner:{' '}
                                                            {bike.owner.email}
                                                        </p>
                                                    </div>
                                                </div>
                                                <Button asChild size="sm" variant="outline">
                                                    <Link to={`/bikes/${bike.id}`}>
                                                        <Eye className="h-4 w-4 mr-1" />
                                                        View
                                                    </Link>
                                                </Button>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>

                    {/* Bookings */}
                    <TabsContent value="bookings">
                        <Card>
                            <CardHeader>
                                <CardTitle>Platform Bookings</CardTitle>
                            </CardHeader>
                            <CardContent>
                                {bookingsLoading ? (
                                    <div className="py-10 text-center text-slate-500">Loading bookings...</div>
                                ) : bookings.length === 0 ? (
                                    <div className="py-10 text-center text-slate-500">No bookings found.</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {bookings.map((b) => (
                                            <div key={b.id} className="py-4 flex items-center justify-between">
                                                <div>
                                                    <p className="font-semibold text-slate-900">{b.bike.title}</p>
                                                    <p className="text-sm text-slate-600">
                                                        Renter: {b.renter.email} •{' '}
                                                        {new Date(b.start_time).toLocaleDateString()} –{' '}
                                                        {new Date(b.end_time).toLocaleDateString()}
                                                    </p>
                                                </div>
                                                <div className="flex items-center gap-3">
                                                    <Badge variant="outline" className="capitalize">
                                                        {b.status}
                                                    </Badge>
                                                    <span className="font-semibold">${b.total_price}</span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>

                    {/* Maintenance */}
                    <TabsContent value="maintenance">
                        <Card>
                            <CardHeader>
                                <CardTitle>Maintenance Tickets</CardTitle>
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

                    {/* Customers Directory */}
                    <TabsContent value="customers">
                        <Card>
                            <CardHeader>
                                <CardTitle className="flex items-center gap-2">
                                    <Users className="h-5 w-5 text-rose-500" />
                                    Registered Users (Read-Only)
                                </CardTitle>
                            </CardHeader>
                            <CardContent>
                                {usersLoading ? (
                                    <div className="py-10 text-center text-slate-500">Loading users...</div>
                                ) : (
                                    <div className="divide-y divide-slate-200">
                                        {users.map((u) => (
                                            <div key={u.id} className="py-3 flex items-center justify-between">
                                                <div>
                                                    <p className="font-medium text-slate-900">
                                                        {u.first_name} {u.last_name}
                                                    </p>
                                                    <p className="text-sm text-slate-600">{u.email}</p>
                                                </div>
                                                <Badge variant="outline" className="capitalize">
                                                    {u.role}
                                                </Badge>
                                            </div>
                                        ))}
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>
                </Tabs>
            </div>
        </div>
    );
};

export default AdminDashboard;
