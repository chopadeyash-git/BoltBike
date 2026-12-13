import { Link } from 'react-router-dom';
import { Bike as BikeIcon, Calendar, Heart, Plus, Star, ArrowRight, Edit, Compass } from 'lucide-react';
import Header from '@/components/Header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { ApprovalStatusBadge } from '@/components/ApprovalStatusBadge';
import { useUser } from '@/hooks/auth/useAuth';
import { useMyBikes } from '@/hooks/useBikes';
import { useMyBookings } from '@/hooks/useBookings';
import { useFavorites } from '@/hooks/useFavorites';

const CustomerPortal = () => {
    const { data: user } = useUser();
    const { data: myBikesResp } = useMyBikes();
    const { data: myBookingsResp } = useMyBookings();
    const { data: favoritesResp } = useFavorites();

    const myBikes = myBikesResp?.data?.results || [];
    const myBookings = myBookingsResp?.data?.results || [];
    const favorites = favoritesResp?.data?.results || [];

    const pendingCount = myBikes.filter((b) => b.approval_status === 'pending').length;

    return (
        <div className="min-h-screen bg-slate-50">
            <Header />

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
                {/* Welcome Header */}
                <div className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-4 shadow-sm">
                    <div className="space-y-1">
                        <p className="text-xs font-semibold uppercase tracking-wider text-rose-600">Customer Portal</p>
                        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
                            Welcome back, {user?.first_name || 'Rider'}
                        </h1>
                        <p className="text-sm text-slate-600">
                            Track your rentals, save favorite bikes, and monitor Superadmin approval for your vehicle
                            submissions.
                        </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        <Button asChild variant="outline">
                            <Link to="/bikes">
                                <Compass className="h-4 w-4 mr-2" />
                                Browse E-Bikes
                            </Link>
                        </Button>
                        <Button asChild className="bg-rose-600 hover:bg-rose-500 text-white">
                            <Link to="/list-bike">
                                <Plus className="h-4 w-4 mr-2" />
                                Submit Vehicle
                            </Link>
                        </Button>
                    </div>
                </div>

                {/* Quick Metrics */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">My Bookings</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">{myBookings.length}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-blue-100 text-blue-700">
                                <Calendar className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">My Vehicles</p>
                                <p className="text-3xl font-bold text-slate-900 mt-1">{myBikes.length}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-emerald-100 text-emerald-700">
                                <BikeIcon className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Pending Approval</p>
                                <p className="text-3xl font-bold text-amber-600 mt-1">{pendingCount}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-amber-100 text-amber-700">
                                <Star className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card>
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-medium text-slate-500 uppercase">Saved Favorites</p>
                                <p className="text-3xl font-bold text-rose-600 mt-1">{favorites.length}</p>
                            </div>
                            <div className="p-3 rounded-xl bg-rose-100 text-rose-700">
                                <Heart className="h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* My Vehicle Submissions & Approval Status */}
                    <Card>
                        <CardHeader className="flex flex-row items-center justify-between">
                            <CardTitle className="text-lg">My Vehicle Submissions</CardTitle>
                            <Button asChild size="sm" variant="ghost">
                                <Link to="/my-bikes">
                                    Manage All
                                    <ArrowRight className="h-4 w-4 ml-1" />
                                </Link>
                            </Button>
                        </CardHeader>
                        <CardContent>
                            {myBikes.length === 0 ? (
                                <div className="py-8 text-center space-y-3">
                                    <p className="text-sm text-slate-500">You haven't submitted any vehicles yet.</p>
                                    <Button asChild size="sm" className="bg-rose-600 hover:bg-rose-500 text-white">
                                        <Link to="/list-bike">List Your First Bike</Link>
                                    </Button>
                                </div>
                            ) : (
                                <div className="space-y-3">
                                    {myBikes.slice(0, 5).map((bike) => (
                                        <div
                                            key={bike.id}
                                            className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between gap-3"
                                        >
                                            <div className="min-w-0">
                                                <div className="flex flex-wrap items-center gap-2">
                                                    <p className="font-semibold text-slate-900 truncate">
                                                        {bike.title}
                                                    </p>
                                                    <ApprovalStatusBadge status={bike.approval_status} />
                                                </div>
                                                <p className="text-xs text-slate-500 mt-0.5">
                                                    {bike.location} • ${bike.daily_rate}/day
                                                </p>
                                                {bike.approval_status === 'rejected' && bike.rejection_reason && (
                                                    <p className="text-xs text-rose-600 mt-1">
                                                        Reason: {bike.rejection_reason}
                                                    </p>
                                                )}
                                            </div>
                                            <Button asChild size="sm" variant="outline">
                                                <Link to={`/edit-bike/${bike.id}`}>
                                                    <Edit className="h-3.5 w-3.5 mr-1" />
                                                    Edit
                                                </Link>
                                            </Button>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </CardContent>
                    </Card>

                    {/* Recent Bookings */}
                    <Card>
                        <CardHeader className="flex flex-row items-center justify-between">
                            <CardTitle className="text-lg">My Recent Rentals</CardTitle>
                            <Button asChild size="sm" variant="ghost">
                                <Link to="/bookings">
                                    View All
                                    <ArrowRight className="h-4 w-4 ml-1" />
                                </Link>
                            </Button>
                        </CardHeader>
                        <CardContent>
                            {myBookings.length === 0 ? (
                                <div className="py-8 text-center space-y-3">
                                    <p className="text-sm text-slate-500">No rentals yet.</p>
                                    <Button asChild size="sm" variant="outline">
                                        <Link to="/bikes">Explore Available Bikes</Link>
                                    </Button>
                                </div>
                            ) : (
                                <div className="space-y-3">
                                    {myBookings.slice(0, 5).map((booking) => (
                                        <div
                                            key={booking.id}
                                            className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between gap-3"
                                        >
                                            <div>
                                                <p className="font-semibold text-slate-900">{booking.bike.title}</p>
                                                <p className="text-xs text-slate-500">
                                                    {new Date(booking.start_time).toLocaleDateString()} –{' '}
                                                    {new Date(booking.end_time).toLocaleDateString()}
                                                </p>
                                            </div>
                                            <div className="flex items-center gap-2">
                                                <Badge variant="outline" className="capitalize">
                                                    {booking.status}
                                                </Badge>
                                                <span className="font-semibold text-sm">${booking.total_price}</span>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </CardContent>
                    </Card>
                </div>
            </div>
        </div>
    );
};

export default CustomerPortal;
