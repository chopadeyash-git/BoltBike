import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MapPin, Star, Battery } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Bike } from '@/lib/types/bike';

interface BikeMapProps {
    bikes: Bike[];
}

type Coords = [number, number];

const DEFAULT_COORDS: Coords = [18.5204, 73.8567]; // Pune fallback

const KNOWN_LOCATIONS: Record<string, Coords> = {
    pune: [18.5204, 73.8567],
    mumbai: [19.076, 72.8777],
    bangalore: [12.9716, 77.5946],
    bengaluru: [12.9716, 77.5946],
    delhi: [28.6139, 77.209],
    hyderabad: [17.385, 78.4867],
    chennai: [13.0827, 80.2707],
    'san francisco': [37.7749, -122.4194],
    oakland: [37.8044, -122.2712],
    berkeley: [37.8715, -122.273],
    'palo alto': [37.4419, -122.143],
    'san jose': [37.3382, -122.0922],
    'marin county': [38.0834, -122.7633],
};

const geocodeCache = new Map<string, Coords>();

const getBikeImageUrl = (bike: Bike) =>
    bike.images.find((img) => img.is_primary)?.image_url || bike.images[0]?.image_url || '/placeholder.svg';

const resolveLocationCoords = async (location: string): Promise<Coords> => {
    const key = location.trim().toLowerCase();
    if (!key) return DEFAULT_COORDS;

    if (geocodeCache.has(key)) {
        return geocodeCache.get(key)!;
    }

    try {
        const stored = localStorage.getItem(`geo:${key}`);
        if (stored) {
            const parsed = JSON.parse(stored) as Coords;
            if (Array.isArray(parsed) && parsed.length === 2) {
                geocodeCache.set(key, parsed);
                return parsed;
            }
        }
    } catch {
        // Ignore storage read failures
    }

    for (const [city, coords] of Object.entries(KNOWN_LOCATIONS)) {
        if (key.includes(city)) {
            geocodeCache.set(key, coords);
            return coords;
        }
    }

    try {
        const response = await fetch(
            `https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(location)}`,
        );
        if (response.ok) {
            const results = (await response.json()) as Array<{ lat: string; lon: string }>;
            if (results.length > 0) {
                const coords: Coords = [parseFloat(results[0].lat), parseFloat(results[0].lon)];
                geocodeCache.set(key, coords);
                try {
                    localStorage.setItem(`geo:${key}`, JSON.stringify(coords));
                } catch {
                    // Ignore storage write failures
                }
                return coords;
            }
        }
    } catch {
        // Fall back to default coordinates if geocoding fails
    }

    geocodeCache.set(key, DEFAULT_COORDS);
    return DEFAULT_COORDS;
};

const BikeMap = ({ bikes }: BikeMapProps) => {
    const mapContainerRef = useRef<HTMLDivElement>(null);
    const mapInstanceRef = useRef<L.Map | null>(null);
    const markersLayerRef = useRef<L.LayerGroup | null>(null);
    const [selectedBike, setSelectedBike] = useState<Bike | null>(null);
    const [bikeCoords, setBikeCoords] = useState<Record<number, Coords>>({});

    // Initialize Leaflet map with OpenStreetMap tiles (no API token required)
    useEffect(() => {
        if (!mapContainerRef.current || mapInstanceRef.current) return;

        const map = L.map(mapContainerRef.current, {
            center: DEFAULT_COORDS,
            zoom: 12,
        });

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '&copy; OpenStreetMap contributors',
            maxZoom: 19,
        }).addTo(map);

        markersLayerRef.current = L.layerGroup().addTo(map);
        mapInstanceRef.current = map;

        return () => {
            map.remove();
            mapInstanceRef.current = null;
            markersLayerRef.current = null;
        };
    }, []);

    // Resolve coordinates for listed bikes
    useEffect(() => {
        let cancelled = false;

        const loadCoords = async () => {
            const resolved: Record<number, Coords> = {};
            const seenCounts: Record<string, number> = {};

            for (const bike of bikes) {
                const base = await resolveLocationCoords(bike.location);
                const bucketKey = `${base[0].toFixed(4)},${base[1].toFixed(4)}`;
                const index = seenCounts[bucketKey] || 0;
                seenCounts[bucketKey] = index + 1;

                // Slightly spread markers sharing the same city center
                const offset = index * 0.004;
                resolved[bike.id] = [base[0] + offset, base[1] + offset];
            }

            if (!cancelled) {
                setBikeCoords(resolved);
            }
        };

        loadCoords();
        return () => {
            cancelled = true;
        };
    }, [bikes]);

    // Render bike price markers and fit map bounds
    useEffect(() => {
        const map = mapInstanceRef.current;
        const layer = markersLayerRef.current;
        if (!map || !layer) return;

        layer.clearLayers();

        const bounds: L.LatLngExpression[] = [];

        bikes.forEach((bike) => {
            const coords = bikeCoords[bike.id];
            if (!coords) return;

            bounds.push(coords);
            const isSelected = selectedBike?.id === bike.id;

            const icon = L.divIcon({
                className: 'custom-bike-price-marker',
                html: `<div style="
                    background: ${isSelected ? '#e11d48' : '#ffffff'};
                    color: ${isSelected ? '#ffffff' : '#111827'};
                    border: 2px solid ${isSelected ? '#be123c' : '#e11d48'};
                    border-radius: 9999px;
                    padding: 4px 10px;
                    font-size: 12px;
                    font-weight: 700;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.2);
                    white-space: nowrap;
                    transform: translate(-50%, -50%);
                ">$${bike.daily_rate}</div>`,
                iconSize: [0, 0],
            });

            const marker = L.marker(coords, { icon });
            marker.on('click', () => setSelectedBike(bike));
            marker.addTo(layer);
        });

        if (bounds.length === 1) {
            map.setView(bounds[0], 13);
        } else if (bounds.length > 1) {
            map.fitBounds(bounds as L.LatLngBoundsExpression, { padding: [40, 40] });
        }
    }, [bikes, bikeCoords, selectedBike]);

    const handleSelectBike = (bike: Bike) => {
        setSelectedBike(bike);
        const coords = bikeCoords[bike.id];
        if (coords && mapInstanceRef.current) {
            mapInstanceRef.current.setView(coords, 14, { animate: true });
        }
    };

    return (
        <div className="space-y-6">
            {/* Map Container */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2">
                    <div
                        ref={mapContainerRef}
                        className="w-full h-96 bg-gray-100 rounded-lg overflow-hidden border z-0"
                    />
                </div>

                {/* Sidebar with bike list */}
                <div className="space-y-4 max-h-96 overflow-y-auto">
                    {bikes.length === 0 ? (
                        <Card className="p-6 text-center text-gray-500 text-sm">
                            No bikes to display on the map.
                        </Card>
                    ) : (
                        bikes.map((bike) => (
                            <Card
                                key={bike.id}
                                className={`p-4 cursor-pointer hover:shadow-md transition-shadow ${
                                    selectedBike?.id === bike.id ? 'ring-2 ring-rose-500' : ''
                                }`}
                                onClick={() => handleSelectBike(bike)}
                            >
                                <div className="flex items-start space-x-3">
                                    <img
                                        src={getBikeImageUrl(bike)}
                                        alt={bike.title}
                                        className="w-16 h-16 rounded-lg object-cover"
                                    />
                                    <div className="flex-1 min-w-0">
                                        <h3 className="font-medium text-gray-900 text-sm leading-tight">{bike.title}</h3>
                                        <p className="text-xs text-gray-600 flex items-center mt-1">
                                            <MapPin className="h-3 w-3 mr-1" />
                                            {bike.location}
                                        </p>
                                        <div className="flex items-center justify-between mt-2">
                                            <div className="flex items-center space-x-2">
                                                <div className="flex items-center">
                                                    <Star className="h-3 w-3 fill-current text-yellow-400" />
                                                    <span className="text-xs font-medium ml-1">4.5</span>
                                                </div>
                                                <div className="flex items-center text-xs text-gray-600">
                                                    <Battery className="h-3 w-3 mr-1" />
                                                    {bike.battery_range}km
                                                </div>
                                            </div>
                                            <div className="text-right">
                                                <span className="font-semibold text-gray-900">${bike.daily_rate}</span>
                                                <span className="text-xs text-gray-600">/day</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </Card>
                        ))
                    )}
                </div>
            </div>

            {/* Selected Bike Details */}
            {selectedBike && (
                <Card className="p-6 bg-rose-50 border-rose-200">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold text-gray-900">Selected Bike</h3>
                        <Button variant="ghost" size="sm" onClick={() => setSelectedBike(null)}>
                            ×
                        </Button>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                            <img
                                src={getBikeImageUrl(selectedBike)}
                                alt={selectedBike.title}
                                className="w-full h-48 rounded-lg object-cover"
                            />
                        </div>
                        <div className="space-y-2">
                            <h4 className="font-medium text-gray-900">{selectedBike.title}</h4>
                            <p className="text-gray-600 flex items-center">
                                <MapPin className="h-4 w-4 mr-1" />
                                {selectedBike.location}
                            </p>
                            <div className="flex items-center space-x-4">
                                <div className="flex items-center">
                                    <Star className="h-4 w-4 fill-current text-yellow-400" />
                                    <span className="font-medium ml-1">4.5</span>
                                    <span className="text-gray-600 ml-1">(0)</span>
                                </div>
                                <div className="flex items-center text-gray-600">
                                    <Battery className="h-4 w-4 mr-1" />
                                    {selectedBike.battery_range}km range
                                </div>
                            </div>
                            <div className="pt-2">
                                <span className="text-xl font-bold text-gray-900">${selectedBike.daily_rate}</span>
                                <span className="text-gray-600"> / day</span>
                            </div>
                            <Button asChild className="w-full bg-rose-500 hover:bg-rose-600 mt-4">
                                <Link to={`/bikes/${selectedBike.id}`}>Book This Bike</Link>
                            </Button>
                        </div>
                    </div>
                </Card>
            )}
        </div>
    );
};

export default BikeMap;
