export type Zone = {
    center: [number, number];
    radius: number;
    distance: number;
    state: 'inside' | 'near' | 'outside';
};

export const colors = { inside: '#047857', near: '#a16207', outside: '#b91c1c' };
