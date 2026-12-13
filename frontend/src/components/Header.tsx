import BookingChat from './BookingChat';
import { AccountTools } from './AccountTools';
import { useState } from 'react';
import { Menu, X, Zap } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { useUser } from '@/hooks/auth/useAuth';
import UserDropdown from './UserDropdown';

const BASE_NAV_LINKS = [
    { to: '/bikes', label: 'Explore Bikes' },
    { to: '/map', label: 'Map' },
    { to: '/how-it-works', label: 'How It Works' },
    { to: '/list-bike', label: 'Rent Your Bike' },
];

const Header = () => {
    const { pathname } = useLocation();
    const { data: user } = useUser();
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

    const navLinks =
        user?.role === 'superadmin'
            ? [
                  { to: '/superadmin', label: 'Superadmin Panel' },
                  { to: '/bikes', label: 'Marketplace' },
                  { to: '/map', label: 'Map' },
              ]
            : user?.role === 'admin'
              ? [
                    { to: '/admin', label: 'Admin Panel' },
                    { to: '/bikes', label: 'Marketplace' },
                    { to: '/map', label: 'Map' },
                ]
              : [
                    ...BASE_NAV_LINKS,
                    ...(user ? [{ to: '/customer', label: 'Customer Portal' }] : []),
                ];

    const isActive = (to: string) => pathname === to || (to !== '/' && pathname.startsWith(`${to}/`));

    return (
        <header className="sticky top-0 z-50 bg-white/95 backdrop-blur border-b border-slate-200 shadow-sm">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div className="flex items-center justify-between gap-3 h-16">
                    {/* Brand Logo */}
                    <Link
                        to="/"
                        className="flex items-center gap-2 shrink-0 text-xl font-bold tracking-tight text-slate-900 hover:opacity-90"
                    >
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-rose-600 text-white shadow-sm">
                            <Zap className="h-4 w-4" aria-hidden="true" />
                        </span>
                        <span>
                            eBike<span className="text-rose-600">Rent</span>
                        </span>
                    </Link>

                    {/* Primary Navigation Links (Desktop) */}
                    <nav aria-label="Primary" className="hidden lg:flex items-center gap-1 shrink-0">
                        {navLinks.map((link) => {
                            const active = isActive(link.to);
                            return (
                                <Link
                                    key={link.to}
                                    to={link.to}
                                    aria-current={active ? 'page' : undefined}
                                    className={`px-3 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-colors ${
                                        active
                                            ? 'bg-rose-50 text-rose-600'
                                            : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'
                                    }`}
                                >
                                    {link.label}
                                </Link>
                            );
                        })}
                    </nav>

                    {/* Right Account & Mobile Menu Controls */}
                    <div className="flex items-center gap-2 shrink-0">
                        {user && <BookingChat key={user.id} />}
                        {user && <AccountTools key={user.id} admin={user.role === "superadmin"} />}
                        <UserDropdown />

                        <Button
                            type="button"
                            variant="outline"
                            size="icon"
                            className="lg:hidden border-slate-300"
                            aria-expanded={mobileMenuOpen}
                            aria-controls="mobile-navigation"
                            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
                            onClick={() => setMobileMenuOpen((prev) => !prev)}
                        >
                            {mobileMenuOpen ? (
                                <X className="h-5 w-5" aria-hidden="true" />
                            ) : (
                                <Menu className="h-5 w-5" aria-hidden="true" />
                            )}
                        </Button>
                    </div>
                </div>

                {/* Mobile & Tablet Navigation + Search Drawer */}
                {mobileMenuOpen && (
                    <div
                        id="mobile-navigation"
                        className="lg:hidden border-t border-slate-200 py-4 space-y-4 bg-white"
                    >
                        <nav aria-label="Mobile Primary" className="grid grid-cols-2 gap-2">
                            {navLinks.map((link) => {
                                const active = isActive(link.to);
                                return (
                                    <Link
                                        key={link.to}
                                        to={link.to}
                                        aria-current={active ? 'page' : undefined}
                                        onClick={() => setMobileMenuOpen(false)}
                                        className={`px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                                            active
                                                ? 'bg-rose-50 text-rose-600 border border-rose-200'
                                                : 'text-slate-700 bg-slate-50 hover:bg-slate-100'
                                        }`}
                                    >
                                        {link.label}
                                    </Link>
                                );
                            })}
                        </nav>
                    </div>
                )}
            </div>
        </header>
    );
};

export default Header;
