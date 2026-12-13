import { Facebook, Twitter, Instagram, Youtube, Zap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Link } from 'react-router-dom';

const Footer = () => {
    return (
        <footer className="bg-slate-950 text-slate-300 border-t border-slate-800 mt-16">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
                <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
                    {/* Company Info */}
                    <div>
                        <Link to="/" className="inline-flex items-center gap-2 text-lg font-bold text-white mb-4">
                            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-600 text-white">
                                <Zap className="h-4 w-4" aria-hidden="true" />
                            </span>
                            <span>
                                eBike<span className="text-rose-400">Rent</span>
                            </span>
                        </Link>
                        <p className="text-slate-400 text-sm mb-4 leading-relaxed">
                            The peer-to-peer e-bike rental marketplace. Discover verified electric bikes from trusted
                            local hosts.
                        </p>
                        <div className="flex space-x-2">
                            <Button variant="outline" size="sm" className="rounded-full border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white" aria-label="Facebook">
                                <Facebook className="h-4 w-4" />
                            </Button>
                            <Button variant="outline" size="sm" className="rounded-full border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white" aria-label="Twitter">
                                <Twitter className="h-4 w-4" />
                            </Button>
                            <Button variant="outline" size="sm" className="rounded-full border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white" aria-label="Instagram">
                                <Instagram className="h-4 w-4" />
                            </Button>
                            <Button variant="outline" size="sm" className="rounded-full border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white" aria-label="YouTube">
                                <Youtube className="h-4 w-4" />
                            </Button>
                        </div>
                    </div>

                    {/* For Riders */}
                    <div>
                        <h4 className="font-semibold text-white mb-4">For Riders</h4>
                        <ul className="space-y-2 text-sm text-slate-400">
                            <li>
                                <Link to="/bikes" className="hover:text-rose-400 transition-colors">
                                    Explore bikes
                                </Link>
                            </li>
                            <li>
                                <Link to="/how-it-works" className="hover:text-rose-400 transition-colors">
                                    How it works
                                </Link>
                            </li>
                            <li>
                                <Link to="/safety" className="hover:text-rose-400 transition-colors">
                                    Safety &amp; insurance
                                </Link>
                            </li>
                            <li>
                                <Link to="/support" className="hover:text-rose-400 transition-colors">
                                    Support
                                </Link>
                            </li>
                        </ul>
                    </div>

                    {/* For Hosts */}
                    <div>
                        <h4 className="font-semibold text-white mb-4">For Hosts</h4>
                        <ul className="space-y-2 text-sm text-slate-400">
                            <li>
                                <Link to="/list-bike" className="hover:text-rose-400 transition-colors">
                                    Rent your bike
                                </Link>
                            </li>
                            <li>
                                <Link to="/my-bikes" className="hover:text-rose-400 transition-colors">
                                    Manage listings
                                </Link>
                            </li>
                            <li>
                                <Link to="/safety" className="hover:text-rose-400 transition-colors">
                                    Host protection
                                </Link>
                            </li>
                            <li>
                                <Link to="/support" className="hover:text-rose-400 transition-colors">
                                    Community
                                </Link>
                            </li>
                        </ul>
                    </div>

                    {/* Company */}
                    <div>
                        <h4 className="font-semibold text-white mb-4">Company</h4>
                        <ul className="space-y-2 text-sm text-slate-400">
                            <li>
                                <Link to="/about" className="hover:text-rose-400 transition-colors">
                                    About
                                </Link>
                            </li>
                            <li>
                                <Link to="/map" className="hover:text-rose-400 transition-colors">
                                    Bike map
                                </Link>
                            </li>
                            <li>
                                <Link to="/contact" className="hover:text-rose-400 transition-colors">
                                    Contact
                                </Link>
                            </li>
                        </ul>
                    </div>
                </div>

                <div className="border-t border-slate-800 mt-8 pt-8 flex flex-col md:flex-row justify-between items-center">
                    <p className="text-slate-400 text-sm">© 2026 eBikeRent. All rights reserved.</p>
                    <div className="flex space-x-6 text-sm text-slate-400 mt-4 md:mt-0">
                        <Link to="/privacy-policy" className="hover:text-rose-400 transition-colors">
                            Privacy Policy
                        </Link>
                        <Link to="/terms-of-service" className="hover:text-rose-500">
                            Terms of Service
                        </Link>
                        <Link to="/privacy-policy" className="hover:text-rose-500">
                            Cookie Policy
                        </Link>
                    </div>
                </div>
            </div>
        </footer>
    );
};

export default Footer;
