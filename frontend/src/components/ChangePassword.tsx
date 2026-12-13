import { useState, type FormEvent } from 'react';
import { toast } from 'sonner';
import { apiRequest } from '@/lib/utils/apiRequest';
import { Button } from './ui/button';
import { Card } from './ui/card';
import { Input } from './ui/input';

export default function ChangePassword() {
    const [saving, setSaving] = useState(false);

    async function submit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        const form = event.currentTarget;
        const data = new FormData(form);
        const newPassword = data.get('new_password');
        if (newPassword !== data.get('confirm')) {
            toast.error('The new passwords do not match.');
            return;
        }
        setSaving(true);
        try {
            await apiRequest('/users/auth/change-password/', {
                method: 'POST',
                body: JSON.stringify({ current_password: data.get('current_password'), new_password: newPassword }),
            });
            form.reset();
            toast.success('Password changed.');
        } catch (error) {
            toast.error(error instanceof Error ? error.message : 'Could not change password.');
        } finally {
            setSaving(false);
        }
    }

    return (
        <Card className="p-6">
            <h2 className="text-xl font-semibold mb-4">Change password</h2>
            <form onSubmit={submit} className="space-y-4">
                <label className="block text-sm font-medium">Current password
                    <Input type="password" name="current_password" autoComplete="current-password" required />
                </label>
                <label className="block text-sm font-medium">New password
                    <Input type="password" name="new_password" autoComplete="new-password" required />
                </label>
                <label className="block text-sm font-medium">Confirm new password
                    <Input type="password" name="confirm" autoComplete="new-password" required />
                </label>
                <Button disabled={saving}>{saving ? 'Saving…' : 'Change password'}</Button>
            </form>
        </Card>
    );
}
