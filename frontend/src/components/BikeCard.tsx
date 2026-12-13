import { useState } from 'react';
import { Heart, Star, Battery, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { getBikeTypeLabel } from '@/lib/constants';
import { Bike } from '@/lib/types/bike';
import BookingProcess from './BookingProcess';
import { useToggleFavorite } from '@/hooks/useFavorites';
import { useBikeRatingStats } from '@/hooks/useRatings';
import { useUser } from '@/hooks/auth/useAuth';
import { toast } from 'sonner';

interface BikeCardProps {
    bike: Bike;
}

const BikeCard = ({ bike }: BikeCardProps) => {
    const { id, title, location, daily_rate, hourly_rate, battery_range, bike_type, status, images, is_favorited } =
        bike;
    const [showBookingProcess, setShowBookingProcess] = useState(false);
    const { data: currentUser } = useUser();
    const isOwnBike = Boolean(currentUser?.id && bike.owner?.id === currentUser.id);

    // Use favorite status from bike object (no separate API call needed)
    const [isFavorite, setIsFavorite] = useState(is_favorited || false);

    // Fetch rating statistics
    const { data: ratingStatsResponse } = useBikeRatingStats(id);
    const ratingStats = ratingStatsResponse?.data?.statistics;

    // Toggle favorite mutation
    const toggleFavoriteMutation = useToggleFavorite();

    let bikeImages = images;
    if (images.length === 0) {
        bikeImages = [
            {
                image_url: '/placeholder.svg',
                alt_text: 'Placeholder image',
            },
        ];
    }

    const available = status === 'available';
    const rating = ratingStats?.average_rating || 0;
    const reviews = ratingStats?.total_ratings || 0;

    const handleBookNow = (e: React.MouseEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setShowBookingProcess(true);
    };

    const handleToggleFavorite = (e: React.MouseEvent) => {
        e.preventDefault();
        e.stopPropagation();
        toggleFavoriteMutation.mutate(id, {
            onSuccess: (response) => {
                const isNowFavorite = response.data?.is_favorite;
                setIsFavorite(isNowFavorite);
            },
        });
    };

    const handleBookingSuccess = (bookingId: number) => {
        setShowBookingProcess(false);
        toast.success('Booking request submitted successfully!');
        // Optionally redirect to bookings page or show success message
    };

    return (
        <>
            <div className="group rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-sm hover:shadow-md transition-all duration-200">
                <Link to={`/bikes/${id}`} className="block">
                    {/* Image Container */}
                    <div className="relative aspect-[4/3] overflow-hidden bg-slate-100">
                        <img
                            src={bikeImages[0].image_url}
                            alt={title}
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                        />
                        <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            aria-label={isFavorite ? 'Remove from favorites' : 'Add to favorites'}
                            className="absolute top-3 right-3 h-8 w-8 p-0 rounded-full bg-white/90 hover:bg-white shadow-sm"
                            onClick={handleToggleFavorite}
                            disabled={toggleFavoriteMutation.isPending}
                        >
                            <Heart className={`h-4 w-4 ${isFavorite ? 'fill-rose-500 text-rose-500' : 'text-slate-700'}`} />
                        </Button>
                        {!available && (
                            <div className="absolute inset-0 bg-slate-950/55 flex items-center justify-center">
                                <Badge variant="secondary" className="bg-white text-slate-900 font-semibold">
                                    Not Available
                                </Badge>
                            </div>
                        )}
                        <Badge className="absolute top-3 left-3 bg-slate-900/85 text-white hover:bg-slate-900">
                            {getBikeTypeLabel(bike_type)}
                        </Badge>
                    </div>

                    {/* Content */}
                    <div className="p-4 space-y-2">
                        <div className="flex items-center justify-between gap-2">
                            <p className="text-xs font-medium text-slate-500 flex items-center truncate">
                                <MapPin className="h-3.5 w-3.5 mr-1 shrink-0 text-rose-500" aria-hidden="true" />
                                <span className="truncate">{location}</span>
                                {bike.distance_km != null && <strong className="shrink-0 text-teal-700">{bike.approximate_pickup ? '≈' : ''}{bike.distance_km.toFixed(2)} km</strong>}
                            </p>
                            {reviews > 0 && (
                                <div className="flex items-center space-x-1 shrink-0">
                                    <Star className="h-3.5 w-3.5 fill-current text-amber-400" aria-hidden="true" />
                                    <span className="text-xs font-semibold text-slate-900">{rating.toFixed(1)}</span>
                                    <span className="text-xs text-slate-500">({reviews})</span>
                                </div>
                            )}
                        </div>

                        <h3 className="font-semibold text-slate-900 group-hover:text-rose-600 transition-colors line-clamp-1">
                            {title}
                        </h3>

                        <div className="flex items-center text-xs text-slate-600">
                            <Battery className="h-3.5 w-3.5 mr-1 text-emerald-600" aria-hidden="true" />
                            <span>{battery_range}km range</span>
                        </div>

                        <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                            <div>
                                <span className="text-base font-bold text-slate-900">₹{daily_rate}</span>
                                <span className="text-xs text-slate-500"> / day</span>
                            </div>
                            {available && !isOwnBike && (
                                <Button
                                    type="button"
                                    size="sm"
                                    className="bg-rose-600 hover:bg-rose-500 text-white rounded-lg"
                                    onClick={handleBookNow}
                                >
                                    Book Now
                                </Button>
                            )}
                            {isOwnBike && (
                                <Badge variant="outline" className="text-xs text-slate-600">
                                    Your Listing
                                </Badge>
                            )}
                        </div>
                    </div>
                </Link>
            </div>

            {/* Booking Process Modal */}
            {showBookingProcess && (
                <BookingProcess
                    deposit={Number(bike.security_deposit ?? 0)}
                    bikeId={id}
                    bikeTitle={title}
                    hourlyRate={hourly_rate}
                    dailyRate={daily_rate}
                    onClose={() => setShowBookingProcess(false)}
                    onSuccess={handleBookingSuccess}
                />
            )}
        </>
    );
};

export default BikeCard;
