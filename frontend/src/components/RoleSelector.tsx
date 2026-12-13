import { Shield, ShieldCheck, User as UserIcon } from 'lucide-react';
import { Label } from '@/components/ui/label';
import { UserRole } from '@/lib/types/auth';

const ROLE_META: Record<UserRole, { label: string; icon: typeof UserIcon }> = {
    customer: { label: 'Customer', icon: UserIcon },
    admin: { label: 'Admin', icon: Shield },
    superadmin: { label: 'Superadmin', icon: ShieldCheck },
};

interface RoleSelectorProps {
    label: string;
    value: UserRole;
    onChange: (role: UserRole) => void;
    roles: UserRole[];
    disabled?: boolean;
}

export const RoleSelector = ({ label, value, onChange, roles, disabled }: RoleSelectorProps) => {
    return (
        <div>
            <Label className="block mb-2">{label}</Label>
            <div className={`grid gap-2 ${roles.length === 2 ? 'grid-cols-2' : 'grid-cols-3'}`}>
                {roles.map((roleKey) => {
                    const { label: optionLabel, icon: Icon } = ROLE_META[roleKey];
                    const selected = value === roleKey;
                    return (
                        <button
                            key={roleKey}
                            type="button"
                            disabled={disabled}
                            onClick={() => onChange(roleKey)}
                            className={`flex items-center justify-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition-colors ${
                                selected
                                    ? 'border-rose-600 bg-rose-50 text-rose-600'
                                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                            }`}
                        >
                            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                            {optionLabel}
                        </button>
                    );
                })}
            </div>
        </div>
    );
};
