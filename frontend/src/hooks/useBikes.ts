import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Bike, CreateBikeData, UpdateBikeData, BikeFilters, BikeImage, SearchArea } from '@/lib/types/bike';
import { APIResponse, PaginatedAPIResponse } from '@/lib/types/api';
import { useToast } from '@/hooks/use-toast';
import { API_BASE_URL, apiRequest, buildQueryString, getAuthToken } from '@/lib/utils/apiRequest';

// API Functions
const bikeApi = {
    // List bikes with optional filtering
    list: async (filters: BikeFilters = {}, area?: SearchArea): Promise<PaginatedAPIResponse<Bike>> => {
        const queryString = buildQueryString(filters);
        const path = area ? '/bikes/nearby/' : '/bikes/';
        return apiRequest(path + (queryString ? '?' + queryString : ''), area ? {
            method: 'POST', body: JSON.stringify(area), cache: 'no-store',
        } : {});
    },

    // Get a specific bike by ID
    get: async (id: number): Promise<APIResponse<Bike>> => {
        return await apiRequest<APIResponse<Bike>>(`/bikes/${id}/`);
    },

    // Create a new bike
    create: async (data: CreateBikeData): Promise<APIResponse<Bike>> => {
        const formData = new FormData();

        // Add all bike data fields
        Object.entries(data).forEach(([key, value]) => {
            if (key === 'image_files' && value) {
                // Handle file uploads
                (value as File[]).forEach((file) => {
                    formData.append('image_files', file);
                });
            } else if (key === 'features' && Array.isArray(value)) {
                // Handle features array
                formData.append('features', JSON.stringify(value));
            } else if (value !== undefined && value !== null) {
                formData.append(key, String(value));
            }
        });

        const response = await fetch(`${API_BASE_URL}/bikes/create/`, {
            method: 'POST',
            headers: {
                Authorization: `Bearer ${getAuthToken()}`,
                // Don't set Content-Type for FormData - browser will set it with boundary
            },
            body: formData,
        });

        const responseData: APIResponse<Bike> = await response.json().catch(() => ({}));

        if (!response.ok) {
            const errorMessage =
                responseData.message ||
                responseData.detail ||
                responseData.error ||
                `HTTP ${response.status}`;
            throw new Error(errorMessage);
        }

        // Handle custom response format
        // if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
        //     if (!responseData.success) {
        //         throw new Error(responseData.message || 'Request failed');
        //     }
        //     return responseData.data;
        // }

        return responseData;
    },

    // Update an existing bike
    update: async (id: number, data: UpdateBikeData): Promise<Bike> => {
        // Check if we have files to upload
        const hasFiles = data.image_files && data.image_files.length > 0;

        if (hasFiles) {
            // Use FormData for file uploads
            const formData = new FormData();

            // Add all bike data fields
            Object.entries(data).forEach(([key, value]) => {
                if (key === 'image_files' && value) {
                    // Handle file uploads
                    (value as File[]).forEach((file) => {
                        formData.append('image_files', file);
                    });
                } else if (key === 'features' && Array.isArray(value)) {
                    // Handle features array
                    formData.append('features', JSON.stringify(value));
                } else if (key === 'delete_image_ids' && Array.isArray(value)) {
                    // Handle delete image IDs array
                    value.forEach((id) => {
                        formData.append('delete_image_ids', String(id));
                    });
                } else if (value !== undefined && value !== null) {
                    formData.append(key, String(value));
                }
            });

            const response = await fetch(`${API_BASE_URL}/bikes/${id}/`, {
                method: 'PATCH',
                headers: {
                    Authorization: `Bearer ${getAuthToken()}`,
                    // Don't set Content-Type for FormData - browser will set it with boundary
                },
                body: formData,
            });

            const responseData: APIResponse<Bike> = await response.json().catch(() => ({}));

            if (!response.ok) {
                const errorMessage =
                    responseData.message ||
                    responseData.detail ||
                    responseData.error ||
                    `HTTP ${response.status}`;
                throw new Error(errorMessage);
            }

            return responseData.data || (responseData as unknown as Bike);
        } else {
            // Use JSON for text-only updates
            const responseData = await apiRequest<APIResponse<Bike>>(`/bikes/${id}/`, {
                method: 'PATCH',
                body: JSON.stringify(data),
            });
            return responseData.data || (responseData as unknown as Bike);
        }
    },

    // Delete a bike
    delete: async (id: number): Promise<void> => {
        await apiRequest<void>(`/bikes/${id}/`, {
            method: 'DELETE',
        });
    },

    // Get user's own bikes
    getMyBikes: async (): Promise<PaginatedAPIResponse<Bike>> => {
        return await apiRequest<PaginatedAPIResponse<Bike>>('/bikes/my-bikes/');
    },

    // Toggle bike status (available/unavailable)
    toggleStatus: async (id: number): Promise<Bike> => {
        const responseData = await apiRequest<APIResponse<Bike>>(`/bikes/${id}/toggle-status/`, {
            method: 'POST',
        });
        return responseData.data || (responseData as unknown as Bike);
    },
};

// Bike Image API functions
const bikeImageApi = {
    // Get images for a specific bike
    list: async (bikeId: number): Promise<BikeImage[]> => {
        return await apiRequest<BikeImage[]>(`/bikes/${bikeId}/images/`);
    },

    // Upload new images to a bike
    upload: async (bikeId: number, files: File[]): Promise<BikeImage[]> => {
        const formData = new FormData();
        files.forEach((file) => {
            formData.append('image', file);
        });

        const response = await fetch(`${API_BASE_URL}/bikes/${bikeId}/images/`, {
            method: 'POST',
            headers: {
                Authorization: `Bearer ${getAuthToken()}`,
            },
            body: formData,
        });

        const responseData: APIResponse<BikeImage[]> = await response.json().catch(() => ({}));

        if (!response.ok) {
            const errorMessage =
                responseData.message ||
                responseData.detail ||
                responseData.error ||
                `HTTP ${response.status}`;
            throw new Error(errorMessage);
        }

        // Handle custom response format
        if (Object.prototype.hasOwnProperty.call(responseData, 'success') && Object.prototype.hasOwnProperty.call(responseData, 'data')) {
            if (!responseData.success) {
                throw new Error(responseData.message || 'Request failed');
            }
            return responseData.data;
        }

        return responseData as unknown as BikeImage[];
    },

    // Delete an image
    delete: async (bikeId: number, imageId: number): Promise<void> => {
        await apiRequest<void>(`/bikes/${bikeId}/images/${imageId}/`, {
            method: 'DELETE',
        });
    },

    // Set an image as primary
    setPrimary: async (bikeId: number, imageId: number): Promise<BikeImage> => {
        return await apiRequest<BikeImage>(`/bikes/${bikeId}/images/${imageId}/set-primary/`, {
            method: 'POST',
        });
    },

    // Update image details
    update: async (bikeId: number, imageId: number, data: Partial<BikeImage>): Promise<BikeImage> => {
        return await apiRequest<BikeImage>(`/bikes/${bikeId}/images/${imageId}/`, {
            method: 'PATCH',
            body: JSON.stringify(data),
        });
    },
};

// Query Keys
export const bikeKeys = {
    all: ['bikes'] as const,
    lists: () => [...bikeKeys.all, 'list'] as const,
    list: (filters: BikeFilters) => [...bikeKeys.lists(), filters] as const,
    details: () => [...bikeKeys.all, 'detail'] as const,
    detail: (id: number) => [...bikeKeys.details(), id] as const,
    myBikes: () => [...bikeKeys.all, 'my-bikes'] as const,
    images: (bikeId: number) => [...bikeKeys.all, 'images', bikeId] as const,
};

// Bikes List Hook
export const useBikes = (filters: BikeFilters = {}, area?: SearchArea, allPages = false) => {
    return useQuery<PaginatedAPIResponse<Bike>, Error>({
        queryKey: [...bikeKeys.list(filters), area, allPages],
        queryFn: async ({ signal }) => {
            const first = await bikeApi.list(filters, area);
            if (!allPages || !first.data.next) return first;
            const results = [...first.data.results];
            let next = first.data.next;
            for (let page = 2; next && !signal.aborted; page++) {
                const response = await bikeApi.list({ ...filters, page }, area);
                results.push(...response.data.results);
                next = response.data.next;
            }
            return { ...first, data: { ...first.data, results, next: null } };
        },
        staleTime: area ? 15000 : 300000,
        gcTime: area ? 0 : 300000,
        retry: 1,
    });
};

// Single Bike Hook
export const useBike = (id: number, refresh = false) => {
    return useQuery({
        queryKey: bikeKeys.detail(id),
        queryFn: () => bikeApi.get(id),
        refetchOnMount: refresh ? "always" : true,
        enabled: !!id,
        staleTime: 1000 * 60 * 10, // 10 minutes
    });
};

// User's Bikes Hook
export const useMyBikes = () => {
    return useQuery<PaginatedAPIResponse<Bike>, Error>({
        queryKey: bikeKeys.myBikes(),
        queryFn: () => bikeApi.getMyBikes(),
        staleTime: 1000 * 60 * 2, // 2 minutes
    });
};

// Create Bike Mutation
export const useCreateBike = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<APIResponse<Bike>, Error, CreateBikeData>({
        mutationFn: (data: CreateBikeData) => bikeApi.create(data),
        onSuccess: (newBike) => {
            // Invalidate and refetch bikes list
            queryClient.invalidateQueries({ queryKey: bikeKeys.lists() });
            queryClient.invalidateQueries({ queryKey: bikeKeys.myBikes() });

            // Add the new bike to cache (matches APIResponse<Bike> returned by bikeApi.get)
            queryClient.setQueryData(bikeKeys.detail(newBike.data.id), newBike);

            toast({
                title: 'Vehicle Submitted for Approval',
                description:
                    newBike.data.approval_status === 'approved'
                        ? 'Your vehicle is live on the marketplace.'
                        : 'Your vehicle request has been sent to the Superadmin for approval before going live.',
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to list bike. Please try again.',
                variant: 'destructive',
            });
        },
    });
};

// Update Bike Mutation
export const useUpdateBike = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<Bike, Error, { id: number; data: UpdateBikeData }>({
        mutationFn: ({ id, data }: { id: number; data: UpdateBikeData }) => bikeApi.update(id, data),
        onSuccess: (updatedBike) => {
            // Update bike in cache
            queryClient.setQueryData(bikeKeys.detail(updatedBike.id), {
                success: true,
                data: updatedBike,
            });

            // Invalidate lists to ensure consistency
            queryClient.invalidateQueries({ queryKey: bikeKeys.lists() });
            queryClient.invalidateQueries({ queryKey: bikeKeys.myBikes() });

            toast({
                title: 'Bike Updated',
                description: 'Your bike has been updated successfully.',
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to update bike. Please try again.',
                variant: 'destructive',
            });
        },
    });
};

// Delete Bike Mutation
export const useDeleteBike = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<void, Error, number>({
        mutationFn: (id: number) => bikeApi.delete(id),
        onSuccess: (_, deletedId) => {
            // Remove bike from cache
            queryClient.removeQueries({ queryKey: bikeKeys.detail(deletedId) });

            // Invalidate lists
            queryClient.invalidateQueries({ queryKey: bikeKeys.lists() });
            queryClient.invalidateQueries({ queryKey: bikeKeys.myBikes() });

            toast({
                title: 'Bike Deleted',
                description: 'Your bike has been successfully deleted.',
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to delete bike. Please try again.',
                variant: 'destructive',
            });
        },
    });
};

// Toggle Bike Status Mutation
export const useToggleBikeStatus = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<
        Bike,
        Error,
        number,
        { previousBike?: APIResponse<Bike>; previousMyBikes?: PaginatedAPIResponse<Bike> }
    >({
        mutationFn: (id: number) => bikeApi.toggleStatus(id),
        onMutate: async (bikeId) => {
            // Cancel outgoing refetches
            await queryClient.cancelQueries({ queryKey: bikeKeys.detail(bikeId) });
            await queryClient.cancelQueries({ queryKey: bikeKeys.myBikes() });

            // Snapshot previous values
            const previousBike = queryClient.getQueryData<APIResponse<Bike>>(bikeKeys.detail(bikeId));
            const previousMyBikes = queryClient.getQueryData<PaginatedAPIResponse<Bike>>(bikeKeys.myBikes());

            // Optimistically update bike status
            if (previousBike?.data) {
                const newStatus = previousBike.data.status === 'available' ? 'unavailable' : 'available';
                queryClient.setQueryData(bikeKeys.detail(bikeId), {
                    ...previousBike,
                    data: {
                        ...previousBike.data,
                        status: newStatus,
                    },
                });
            }

            // Optimistically update in my bikes list
            if (previousMyBikes?.data?.results) {
                queryClient.setQueryData(bikeKeys.myBikes(), {
                    ...previousMyBikes,
                    data: {
                        ...previousMyBikes.data,
                        results: previousMyBikes.data.results.map((bike) =>
                            bike.id === bikeId
                                ? { ...bike, status: bike.status === 'available' ? 'unavailable' : 'available' }
                                : bike,
                        ),
                    },
                });
            }

            return { previousBike, previousMyBikes };
        },
        onSuccess: (updatedBike) => {
            // Update with actual server response
            queryClient.setQueryData(bikeKeys.detail(updatedBike.id), {
                success: true,
                data: updatedBike,
            });

            toast({
                title: 'Status Updated',
                description: `Bike is now ${updatedBike.status}`,
            });
        },
        onError: (error: Error, bikeId, context) => {
            // Rollback optimistic updates
            if (context?.previousBike) {
                queryClient.setQueryData(bikeKeys.detail(bikeId), context.previousBike);
            }
            if (context?.previousMyBikes) {
                queryClient.setQueryData(bikeKeys.myBikes(), context.previousMyBikes);
            }

            toast({
                title: 'Error',
                description: error.message || 'Failed to update bike status. Please try again.',
                variant: 'destructive',
            });
        },
        onSettled: (_, __, bikeId) => {
            // Always invalidate to ensure server state
            queryClient.invalidateQueries({ queryKey: bikeKeys.detail(bikeId) });
            queryClient.invalidateQueries({ queryKey: bikeKeys.myBikes() });
        },
    });
};

// Bike Images Hook
export const useBikeImages = (bikeId: number) => {
    return useQuery({
        queryKey: bikeKeys.images(bikeId),
        queryFn: () => bikeImageApi.list(bikeId),
        enabled: !!bikeId,
        staleTime: 1000 * 60 * 10, // 10 minutes
    });
};

// Upload Bike Images Mutation
export const useUploadBikeImages = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<BikeImage[], Error, { bikeId: number; files: File[] }>({
        mutationFn: ({ bikeId, files }: { bikeId: number; files: File[] }) => bikeImageApi.upload(bikeId, files),
        onSuccess: (newImages, { bikeId }) => {
            // Invalidate bike images
            queryClient.invalidateQueries({ queryKey: bikeKeys.images(bikeId) });

            // Invalidate bike details to update image list
            queryClient.invalidateQueries({ queryKey: bikeKeys.detail(bikeId) });

            toast({
                title: 'Images Uploaded',
                description: `${newImages.length} image(s) uploaded successfully.`,
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to upload images. Please try again.',
                variant: 'destructive',
            });
        },
    });
};

// Delete Bike Image Mutation
export const useDeleteBikeImage = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<void, Error, { bikeId: number; imageId: number }>({
        mutationFn: ({ bikeId, imageId }: { bikeId: number; imageId: number }) => bikeImageApi.delete(bikeId, imageId),
        onSuccess: (_, { bikeId }) => {
            // Invalidate bike images
            queryClient.invalidateQueries({ queryKey: bikeKeys.images(bikeId) });

            // Invalidate bike details
            queryClient.invalidateQueries({ queryKey: bikeKeys.detail(bikeId) });

            toast({
                title: 'Image Deleted',
                description: 'Image has been deleted successfully.',
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to delete image. Please try again.',
                variant: 'destructive',
            });
        },
    });
};

// Set Primary Image Mutation
export const useSetPrimaryImage = () => {
    const queryClient = useQueryClient();
    const { toast } = useToast();

    return useMutation<BikeImage, Error, { bikeId: number; imageId: number }>({
        mutationFn: ({ bikeId, imageId }: { bikeId: number; imageId: number }) =>
            bikeImageApi.setPrimary(bikeId, imageId),
        onSuccess: (_, { bikeId }) => {
            // Invalidate bike images
            queryClient.invalidateQueries({ queryKey: bikeKeys.images(bikeId) });

            // Invalidate bike details
            queryClient.invalidateQueries({ queryKey: bikeKeys.detail(bikeId) });

            toast({
                title: 'Primary Image Set',
                description: 'Image has been set as primary successfully.',
            });
        },
        onError: (error: Error) => {
            toast({
                title: 'Error',
                description: error.message || 'Failed to set primary image. Please try again.',
                variant: 'destructive',
            });
        },
    });
};
