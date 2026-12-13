import { ArrowRight, Zap, Shield, Leaf, CheckCircle2 } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';

const Hero = () => {
    const features = [
        {
            icon: Zap,
            title: 'Fast & Efficient',
            description: 'Long-range electric bikes ready for daily commutes or weekend rides.',
            accent: 'text-amber-400 bg-amber-400/10 border-amber-400/20',
        },
        {
            icon: Shield,
            title: 'Safe & Secure',
            description: 'Verified bikes, inspected hardware, and trusted local hosts.',
            accent: 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20',
        },
        {
            icon: Leaf,
            title: 'Eco-Friendly',
            description: 'Zero-emission urban mobility that cuts traffic and carbon footprint.',
            accent: 'text-sky-400 bg-sky-400/10 border-sky-400/20',
        },
    ];

    return (
        <section className="relative overflow-hidden bg-slate-950 text-white border-b border-slate-800">
            {/* Subtle CSS architectural grid & ambient glow */}
            <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0"
                style={{
                    backgroundImage:
                        'radial-gradient(circle at 18% 20%, rgba(244, 63, 94, 0.16), transparent 42%), radial-gradient(circle at 82% 75%, rgba(16, 185, 129, 0.12), transparent 40%), linear-gradient(to right, rgba(148, 163, 184, 0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(148, 163, 184, 0.06) 1px, transparent 1px)',
                    backgroundSize: '100% 100%, 100% 100%, 48px 48px, 48px 48px',
                }}
            />

            <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-20">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
                    {/* Left Column: Headline, CTAs, Stats */}
                    <div className="lg:col-span-7 space-y-7">
                        <div className="inline-flex items-center gap-2 rounded-full border border-rose-500/40 bg-rose-500/10 px-3.5 py-1.5 text-xs font-semibold tracking-wide text-rose-300 uppercase">
                            <CheckCircle2 className="h-3.5 w-3.5 text-rose-400" />
                            Peer-to-Peer E-Bike Marketplace
                        </div>

                        <div className="space-y-4">
                            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-white leading-[1.08]">
                                Ride the Future.
                                <span className="block text-rose-400 mt-1">Go Electric.</span>
                            </h1>
                            <p className="text-base sm:text-lg text-slate-300 max-w-2xl leading-relaxed">
                                Discover verified electric bikes from local hosts near you. Instant booking, flexible
                                hourly or daily rates, and effortless city travel.
                            </p>
                        </div>

                        {/* CTAs */}
                        <div className="flex flex-col sm:flex-row gap-3.5">
                            <Button
                                asChild
                                size="lg"
                                className="bg-rose-600 hover:bg-rose-500 text-white font-semibold px-7 h-12 rounded-xl shadow-lg shadow-rose-950/50 transition-colors"
                            >
                                <Link to="/bikes">
                                    Explore E-Bikes
                                    <ArrowRight className="ml-2 h-4 w-4" />
                                </Link>
                            </Button>
                            <Button
                                asChild
                                size="lg"
                                variant="outline"
                                className="border-slate-600 bg-slate-900/70 text-white hover:bg-slate-800 hover:text-white font-semibold px-7 h-12 rounded-xl transition-colors"
                            >
                                <Link to="/list-bike">List Your Bike</Link>
                            </Button>
                        </div>
                    </div>

                    {/* Right Column: Clean Feature Highlights Card */}
                    <div className="lg:col-span-5">
                        <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 sm:p-6 shadow-2xl space-y-4">
                            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                                <span className="text-sm font-semibold text-white">Why ride with eBikeRent</span>
                                <span className="text-xs font-medium text-emerald-400">Ready to ride</span>
                            </div>

                            <div className="space-y-3">
                                {features.map((feature) => (
                                    <div
                                        key={feature.title}
                                        className="flex items-start gap-3.5 rounded-xl border border-slate-800/80 bg-slate-950/60 p-4 transition-colors hover:border-slate-700"
                                    >
                                        <div className={`rounded-lg border p-2.5 shrink-0 ${feature.accent}`}>
                                            <feature.icon className="h-5 w-5" />
                                        </div>
                                        <div>
                                            <h3 className="text-sm font-semibold text-white">{feature.title}</h3>
                                            <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                                                {feature.description}
                                            </p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </section>
    );
};

export default Hero;
