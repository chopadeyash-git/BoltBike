import { NearbyFilter } from '@/components/LocationControls';
import type { SearchArea } from '@/lib/types/bike';
import { useState } from 'react';
import { Loader } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import Header from '@/components/Header';
import BikeMap from '@/components/BikeMap';
import { useBikes } from '@/hooks/useBikes';
import { BikeType } from '@/lib/types/bike';
import { BIKE_TYPES } from '@/lib/constants/bike';

const Map = () => {
    const [area, setArea] = useState<SearchArea>();
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedType, setSelectedType] = useState('');

    const { data: bikeResponse, isLoading, error } = useBikes({
        ...(searchQuery && { search: searchQuery }),
        ...(selectedType && { bike_type: selectedType as BikeType }),
        available_only: true,
    }, area, true);

    const bikes = bikeResponse?.data?.results || [];

    return (
        <div className="min-h-screen bg-gray-50">
            <Header />

            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
                {/* Header */}
                <div className="mb-6">
                    <h1 className="text-3xl font-bold text-gray-900 mb-2">E-bikes Near You</h1>
                    <p className="text-gray-600">{bikes.length} bikes available on map</p>
                </div>

                {/* Search and Filter Bar */}
                <Card className="mb-6">
                    <CardContent className="p-4">
                        <div className="flex flex-col md:flex-row gap-4">
                            <div className="flex-1">
                                <Input
                                    placeholder="Search by bike name or location..."
                                    value={searchQuery}
                                    onChange={(e) => setSearchQuery(e.target.value)}
                                    className="w-full"
                                />
                            </div>
                            <div className="flex gap-2">
                                <select
                                    value={selectedType}
                                    onChange={(e) => setSelectedType(e.target.value)}
                                    className="px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-rose-500"
                                >
                                    <option value="">All Types</option>
                                    {BIKE_TYPES.map((type) => (
                                        <option key={type.value} value={type.value}>
                                            {type.label}
                                        </option>
                                    ))}
                                </select>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                <NearbyFilter area={area} onChange={setArea} />
                {isLoading ? (
                    <div className="flex justify-center items-center py-12">
                        <Loader className="h-8 w-8 animate-spin text-gray-500" />
                        <span className="ml-2 text-gray-500">Loading map...</span>
                    </div>
                ) : error ? (
                    <div className="text-center py-12">
                        <p className="text-red-500">Error loading bikes for map. Please try again.</p>
                    </div>
                ) : (
                    <BikeMap bikes={bikes} area={area} />
                )}
            </div>
        </div>
    );
};

export default Map;
