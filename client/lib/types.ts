export type Role = "user" | "assistant";
export interface ChatEntry{
    role: Role;
    text: string;
}

export interface ChatRequestBody {
    message: string;
    history: ChatEntry[];
}

export interface PendingCalendarConfirmation {
    confirmation_id: string;
    title: string;
    date: string;
    time: string;
}

export interface ChatResponseBody {
    reply: string;
    pending_confirmations: PendingCalendarConfirmation[];
}

export interface ConfirmationRequestBody {
    confirmation_id: string;
    approved: boolean;
}

export interface ConfirmationResponseBody {
    reply: string;
}