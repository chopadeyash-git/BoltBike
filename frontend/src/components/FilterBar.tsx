import { RotateCcw, MapPin, DollarSign } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuTrigger,
    DropdownMenuLabel,
    DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';
import { Slider } from '@/components/ui/slider';
import { DEFAULT_MAX_PRICE, useFilter } from '@/contexts/FilterContext';

const FilterBar = () => {
    const { filterState, toggleBikeType, updateFilterState, resetFilterState } = useFilter();
    const bikeTypes = ['mountain', 'city', 'cargo', 'folding', 'road', 'hybrid'];

    const hasActiveFilters =
        filterState.selectedTypes.length > 0 ||
        filterState.priceRange[0] > 0 ||
        filterState.priceRange[1] < DEFAULT_MAX_PRICE ||
        filterState.showMap;

    return (
        <div className="sticky top-16 z-40 bg-white/95 backdrop-blur border-b border-slate-200 py-3">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div className="flex flex-wrap items-center justify-between gap-3">
                    {/* Filter Categories */}
                    <div className="flex items-center gap-2 overflow-x-auto py-1">
                        {bikeTypes.map((type) => {
                            const selected = filterState.selectedTypes.includes(type);
                            return (
                                <button
                                    key={type}
                                    type="button"
                                    onClick={() => toggleBikeType(type)}
                                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold whitespace-nowrap border transition-colors ${
                                        selected
                                            ? 'bg-rose-600 text-white border-rose-600'
                                            : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-rose-300 hover:bg-rose-50'
                                    }`}
                                >
                                    {type.charAt(0).toUpperCase() + type.slice(1)}
                                </button>
                            );
                        })}
                    </div>

                    {/* Filter Controls */}
                    <div className="flex items-center gap-2">
                        <DropdownMenu>
                            <DropdownMenuTrigger asChild>
                                <Button variant="outline" size="sm" className="border-slate-300 text-slate-700">
                                    <DollarSign className="h-4 w-4 mr-1" aria-hidden="true" />
                                    Price
                                    {(filterState.priceRange[0] > 0 ||
                                        filterState.priceRange[1] < DEFAULT_MAX_PRICE) && (
                                        <Badge variant="secondary" className="ml-1.5 bg-rose-100 text-rose-700">
                                            ${filterState.priceRange[0]}-${filterState.priceRange[1]}
                                        </Badge>
                                    )}
                                </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent className="w-80 p-4">
                                <DropdownMenuLabel>Price Range per Day</DropdownMenuLabel>
                                <DropdownMenuSeparator />
                                <div className="space-y-4 pt-2">
                                    <Slider
                                        value={filterState.priceRange}
                                        onValueChange={(value) =>
                                            updateFilterState({ priceRange: value as [number, number] })
                                        }
                                        max={DEFAULT_MAX_PRICE}
                                        min={0}
                                        step={10}
                                        className="w-full"
                                    />
                                    <div className="flex justify-between text-sm text-slate-600">
                                        <span>${filterState.priceRange[0]}</span>
                                        <span>
                                            ${filterState.priceRange[1]}
                                            {filterState.priceRange[1] >= DEFAULT_MAX_PRICE ? '+' : ''}
                                        </span>
                                    </div>
                                </div>
                            </DropdownMenuContent>
                        </DropdownMenu>

                        <Button
                            type="button"
                            size="sm"
                            variant={filterState.showMap ? 'default' : 'outline'}
                            className={
                                filterState.showMap
                                    ? 'bg-rose-600 hover:bg-rose-500 text-white'
                                    : 'border-slate-300 text-slate-700'
                            }
                            onClick={() => updateFilterState({ showMap: !filterState.showMap })}
                        >
                            <MapPin className="h-4 w-4 mr-1" aria-hidden="true" />
                            <span>{filterState.showMap ? 'List View' : 'Map View'}</span>
                        </Button>

                        {hasActiveFilters && (
                            <Button
                                type="button"
                                size="sm"
                                variant="ghost"
                                onClick={resetFilterState}
                                className="text-slate-600 hover:text-slate-900"
                            >
                                <RotateCcw className="h-3.5 w-3.5 mr-1" aria-hidden="true" />
                                Reset
                            </Button>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
};

export default FilterBar;
