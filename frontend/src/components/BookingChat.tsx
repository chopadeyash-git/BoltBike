import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, MessageCircle, Send } from 'lucide-react';
import { useUser } from '@/hooks/auth/useAuth';
import { apiRequest } from '@/lib/utils/apiRequest';
import type { Booking } from '@/lib/types/booking';
import { Button } from './ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from './ui/dialog';

type Contact = { id: number; name: string; bike: string };
type Thread = Contact & { unread: number; latest: string };
type Message = { id: number; mine: boolean; body: string; created_at: string; read: boolean };
type Page = { messages: Message[]; more: boolean };

function useInbox(poll: boolean) {
    const { data: user } = useUser();
    return useQuery({
        queryKey: ['chat-inbox', user?.id],
        queryFn: () => apiRequest<Thread[]>('/bookings/inbox/'),
        enabled: !!user,
        refetchInterval: poll ? 5000 : false,
        staleTime: 5000,
        gcTime: 0,
        retry: false,
    });
}

function Conversation({ contact }: { contact: Contact }) {
    const path = '/bookings/' + contact.id + '/messages/';
    const client = useQueryClient();
    const [messages, setMessages] = useState<Message[]>([]);
    const [older, setOlder] = useState(false);
    const [loading, setLoading] = useState(true);
    const [offline, setOffline] = useState(false);
    const [draft, setDraft] = useState('');
    const [sending, setSending] = useState(false);
    const [error, setError] = useState('');
    const pending = useRef<{ body: string; client_id: string }>();
    const list = useRef<HTMLDivElement>(null);
    const follow = useRef(true);
    const oldHeight = useRef(0);
    const [fetching, setFetching] = useState(false);

    useLayoutEffect(() => {
        const node = list.current;
        if (!node) return;
        if (oldHeight.current) {
            node.scrollTop += node.scrollHeight - oldHeight.current;
            oldHeight.current = 0;
        } else if (follow.current) node.scrollTop = node.scrollHeight;
    }, [messages]);

    useEffect(() => {
        const controller = new AbortController();
        let timer: number;
        let cursor = 0;
        async function poll() {
            let delay = 2000;
            try {
                if (document.hidden) return;
                const page = await apiRequest<Page>(path + (cursor ? '?after=' + cursor : ''), {
                    signal: controller.signal,
                });
                if (controller.signal.aborted) return;
                if (!cursor) setOlder(page.more);
                else if (page.more) delay = 0;
                if (page.messages.length) {
                    cursor = page.messages[page.messages.length - 1].id;
                    setMessages(previous => {
                        const ids = new Set(previous.map(item => item.id));
                        return [...previous, ...page.messages.filter(item => !ids.has(item.id))].sort((a, b) => a.id - b.id);
                    });
                }
                setOffline(false);
                setLoading(false);
            } catch {
                if (!controller.signal.aborted) setOffline(true);
            } finally {
                if (!controller.signal.aborted) timer = window.setTimeout(poll, delay);
            }
        }
        void poll();
        return () => {
            controller.abort();
            window.clearTimeout(timer);
        };
    }, [path]);

    useEffect(() => {
        const node = list.current;
        if (!node) return;
        const observer = new IntersectionObserver(entries => {
            if (document.hidden) return;
            const ids = entries.filter(entry => entry.isIntersecting)
                .map(entry => Number(entry.target.getAttribute('data-unread'))).slice(0, 50);
            if (!ids.length) return;
            void apiRequest(path, { method: 'PATCH', body: JSON.stringify({ ids }) })
                .then(() => {
                    setMessages(items => items.map(item => ids.includes(item.id) ? { ...item, read: true } : item));
                    return client.invalidateQueries({ queryKey: ['chat-inbox'] });
                }).catch(() => setError('Couldn’t update unread count. Reopen the chat to retry.'));
        }, { root: node });
        const observe = () => {
            observer.disconnect();
            if (!document.hidden) node.querySelectorAll('[data-unread]').forEach(item => observer.observe(item));
        };
        observe();
        document.addEventListener('visibilitychange', observe);
        return () => {
            observer.disconnect();
            document.removeEventListener('visibilitychange', observe);
        };
    }, [messages, client, path]);

    async function loadOlder() {
        setFetching(true);
        try {
            const page = await apiRequest<Page>(path + '?before=' + messages[0].id);
            oldHeight.current = list.current?.scrollHeight ?? 0;
            setOlder(page.more);
            setMessages(items => [...page.messages, ...items]);
        } catch {
            setError('Couldn’t load earlier messages. Try again.');
        } finally {
            setFetching(false);
        }
    }

    async function send() {
        const body = draft.trim();
        if (!body || sending) return;
        setSending(true);
        setError('');
        try {
            if (pending.current?.body !== body) pending.current = { body, client_id: crypto.randomUUID() };
            const sent = await apiRequest<Message>(path, { method: 'POST', body: JSON.stringify(pending.current) });
            pending.current = undefined;
            setDraft('');
            follow.current = true;
            setMessages(items => items.some(item => item.id === sent.id) ? items : [...items, sent]);
            void client.invalidateQueries({ queryKey: ['chat-inbox'] });
        } catch {
            setError('Send unconfirmed. Retry with the same text to avoid duplicates.');
        } finally {
            setSending(false);
        }
    }

    return <>
        <div ref={list} role="log" aria-label="Booking conversation" className="h-[min(45vh,420px)] space-y-3 overflow-y-auto rounded-xl bg-slate-50 p-3"
            onScroll={e => {
                const node = e.currentTarget;
                follow.current = node.scrollHeight - node.scrollTop - node.clientHeight < 60;
            }}>
            {older && <Button size="sm" variant="ghost" disabled={fetching} onClick={loadOlder}>Load earlier messages</Button>}
            {!messages.length && <p className="py-8 text-center text-sm text-slate-500">
                {loading ? 'Loading conversation…' : 'Send the first message about this booking.'}
            </p>}
            {messages.map(item => <div key={item.id} data-unread={!item.mine && !item.read ? item.id : undefined}
                className={'w-fit max-w-[85%] rounded-2xl px-3 py-2 text-sm ' + (item.mine ? 'ml-auto rounded-br-sm bg-rose-600 text-white' : 'rounded-bl-sm border bg-white text-slate-900')}>
                <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">{item.body}</p>
                <time className="mt-1 block text-[11px] opacity-80">{new Date(item.created_at).toLocaleString()}</time>
            </div>)}
        </div>
        {(offline || error) && <p role="alert" className="text-sm text-red-700">{offline ? 'Connection lost. Reconnecting…' : error}</p>}
        <form className="flex gap-2" onSubmit={event => { event.preventDefault(); void send(); }}>
            <textarea aria-label="Message" rows={2} maxLength={2000} value={draft} disabled={sending}
                placeholder="Write a message…" onChange={e => setDraft(e.target.value)}
                onKeyDown={e => {
                    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                        e.preventDefault();
                        void send();
                    }
                }} className="min-w-0 flex-1 resize-none rounded-lg border p-2 text-sm" />
            <Button disabled={!draft.trim() || sending || loading} className="self-end"><Send size={16} />Send</Button>
        </form>
    </>;
}

export default function BookingChat({ booking, renter }: { booking?: Booking; renter?: boolean }) {
    const inbox = useInbox(!booking);
    const [selected, setSelected] = useState<Contact>();
    const person = renter ? booking?.bike.owner : booking?.renter;
    const contact = booking && person ? {
        id: booking.id, bike: booking.bike.title, name: person.first_name + ' ' + person.last_name,
    } : selected;
    const count = (inbox.data ?? []).reduce((sum, thread) =>
        !booking || booking.id === thread.id ? sum + thread.unread : sum, 0);
    return <Dialog onOpenChange={open => { if (!open) setSelected(undefined); }}>
        <DialogTrigger asChild>
            <Button variant={booking ? 'outline' : 'ghost'} size={booking ? 'sm' : 'icon'} className="relative"
                aria-label={booking ? 'Chat about ' + booking.bike.title : 'Messages, ' + count + ' unread'}>
                <MessageCircle size={18} />{booking && 'Chat'}
                {count > 0 && <span className="absolute -right-2 -top-2 rounded-full bg-rose-600 px-1.5 text-xs text-white">{count}</span>}
            </Button>
        </DialogTrigger>
        <DialogContent className="max-h-[95dvh] overflow-auto">
            <DialogHeader>
                <DialogTitle>{contact?.name || 'Messages'}</DialogTitle>
                <DialogDescription>{contact ? contact.bike + ' · Booking #' + contact.id : 'Your booking conversations'}</DialogDescription>
            </DialogHeader>
            {selected && <Button variant="ghost" size="sm" className="w-fit" onClick={() => setSelected(undefined)}><ArrowLeft size={15} />All messages</Button>}
            {contact ? <Conversation key={contact.id} contact={contact} /> :
                <div className="max-h-[55vh] overflow-y-auto">
                    {inbox.isError && <p>Couldn’t refresh messages. Retrying…</p>}
                    {inbox.data?.length === 0 && <a href="/bookings" className="text-sm underline">Open Bookings to start a chat</a>}
                    {inbox.data?.map(thread => <button key={thread.id} onClick={() => setSelected(thread)}
                        className="flex w-full items-center justify-between gap-3 border-b p-3 text-left hover:bg-slate-50">
                        <span><strong>{thread.name}</strong><span className="block text-sm">{thread.bike} · #{thread.id}</span></span>
                        {!!thread.unread && <span className="rounded-full bg-rose-600 px-2 text-sm text-white">{thread.unread}</span>}
                    </button>)}
                </div>}
        </DialogContent>
    </Dialog>;
}
