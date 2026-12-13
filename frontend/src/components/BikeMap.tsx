import { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { MapPin, Star, Battery } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Bike, SearchArea } from '@/lib/types/bike';

interface BikeMapProps {
    bikes: Bike[];
    area?: SearchArea;
}

type Coords = [number, number];

const DEFAULT_COORDS: Coords = [18.5204, 73.8567];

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

const resolveLocationCoords = async (location: string): Promise<Coords | undefined> => {
    const key = location.trim().toLowerCase();
    if (!key) return;

    if (geocodeCache.has(key)) {
        return geocodeCache.get(key)!;
    }

    try {
        const stored = localStorage.getItem(`pickup-approx:${key}`);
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
                    localStorage.setItem(`pickup-approx:${key}`, JSON.stringify(coords));
                } catch {
                    // Ignore storage write failures
                }
                return coords;
            }
        }
    } catch {
        // Keep unresolved listings in the sidebar.
    }

    return undefined;
};

const getBikeImageUrl = (bike: Bike) =>
    bike.images.find((img) => img.is_primary)?.image_url || bike.images[0]?.image_url || '/placeholder.svg';

const BikeMap = ({ bikes: listings, area }: BikeMapProps) => {
    const [fallbacks, setFallbacks] = useState<Record<string, Coords>>({});
    useEffect(() => {
        if (area) return;
        let stopped = false;
        const missing = new Set(listings.filter(bike => bike.pickup_lat == null).map(bike => bike.location));
        async function resolve() {
            const locations: Record<string, Coords> = {};
            for (const location of missing) {
                const coords = await resolveLocationCoords(location);
                if (stopped) return;
                if (coords) locations[location] = coords;
            }
            if (!stopped && missing.size) setFallbacks(locations);
        }
        void resolve();
        return () => { stopped = true; };
    }, [area, listings]);
    const bikes = useMemo(() => listings.map(bike => {
        const coords = fallbacks[bike.location];
        if (area || bike.pickup_lat != null || !Array.isArray(coords)) return bike;
        return { ...bike, pickup_lat: coords[0], pickup_lng: coords[1], approximate_pickup: true };
    }), [area, listings, fallbacks]);
    const mapContainerRef = useRef<HTMLDivElement>(null);
    const mapInstanceRef = useRef<L.Map | null>(null);
    const markersLayerRef = useRef<L.LayerGroup | null>(null);
    const [selectedBike, setSelectedBike] = useState<Bike | null>(null);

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

    useEffect(() => {
        const map = mapInstanceRef.current;
        const layer = markersLayerRef.current;
        if (!map || !layer) return;
        layer.clearLayers();
        const bounds = L.latLngBounds([]);
        if (area) {
            const ring = L.circle(area, { radius: area.radius * 1000, color: '#0f766e', fillOpacity: 0.06, weight: 2 });
            ring.addTo(layer);
            bounds.extend(ring.getBounds());
            L.circleMarker(area, { radius: 8, color: '#fff', fillColor: '#2563eb', fillOpacity: 1 })
                .bindTooltip('Your location').addTo(layer);
        }
        const groups = new Map<string, Bike[]>();
        for (const bike of bikes) {
            if (bike.pickup_lat == null || bike.pickup_lng == null) continue;
            const key = bike.pickup_lat + ',' + bike.pickup_lng;
            const group = groups.get(key) ?? [];
            group.push(bike);
            groups.set(key, group);
        }
        for (const group of groups.values()) {
            const bike = group[0];
            const coords: Coords = [bike.pickup_lat!, bike.pickup_lng!];
            bounds.extend(coords);
            const label = group.length > 1 ? group.length + ' bikes' : '₹' + Number(bike.daily_rate);
            const icon = L.divIcon({
                className: 'custom-bike-price-marker',
                html: '<div class="rounded-full border-2 border-rose-600 bg-white py-1 text-center text-xs font-bold shadow-md">' + label + '</div>',
                iconSize: [82, 30],
                iconAnchor: [41, 36],
                popupAnchor: [0, -34],
            });
            const menu = document.createElement('div');
            menu.className = 'max-h-48 overflow-auto';
            for (const item of group) {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'block w-full border-b py-2 text-left font-semibold text-rose-700';
                button.textContent = item.title + ' · ₹' + item.daily_rate + '/day';
                button.onclick = () => setSelectedBike(item);
                menu.append(button);
            }
            const marker = L.marker(coords, { icon, title: group.map(item => item.title).join(', ') });
            menu.prepend(document.createTextNode(bike.approximate_pickup ? 'Approximate pickup' : 'Pickup point'));
            marker.bindPopup(menu).addTo(layer);
            marker.on('click', () => setSelectedBike(bike));
        }
        if (bounds.isValid()) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 15 });
    }, [area, bikes]);

    const handleSelectBike = (bike: Bike) => {
        setSelectedBike(bike);
        if (bike.pickup_lat != null && bike.pickup_lng != null) {
            mapInstanceRef.current?.setView([bike.pickup_lat, bike.pickup_lng], 15);
        }
    };

    return (
        <div className="space-y-6">
            {area && <p className="text-sm text-slate-600">Blue dot · Your location &nbsp; / &nbsp; Green circle · {area.radius} km search area</p>}
            {bikes.some(bike => bike.pickup_lat == null) && <p className="text-sm text-slate-600">Listings without pickup pins appear in the list only.</p>}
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
                                            {bike.distance_km != null && ' · ' + bike.distance_km.toFixed(2) + ' km'}
                                            {bike.approximate_pickup && ' · Approximate'}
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
                                                <span className="font-semibold text-gray-900">₹{bike.daily_rate}</span>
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
            {selectedBike && bikes.some(bike => bike.id === selectedBike.id) && (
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
                                <span className="text-xl font-bold text-gray-900">₹{selectedBike.daily_rate}</span>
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
