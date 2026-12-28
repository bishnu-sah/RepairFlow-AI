const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8001').replace(/\/$/, '');
// Share identical in-flight reads across mounted views. Results are never cached
// beyond the request, so each sync observes the latest backend state.
const inFlightReads = new Map<string, Promise<unknown>>();
export class ApiError extends Error { constructor(message:string,public readonly status:number){super(message);this.name='ApiError'} }
export async function rootApi<T>(path: string, init?: RequestInit): Promise<T> {
  return requestJson<T>(`${base}${path}`, init);
}
export function notifyDataChanged(){window.dispatchEvent(new Event('repairflow:data-changed'))}
export async function sessionIdForVisit(visitId:number){
  const namespace=new Uint8Array([0x6b,0xa7,0xb8,0x11,0x9d,0xad,0x11,0xd1,0x80,0xb4,0x00,0xc0,0x4f,0xd4,0x30,0xc8]);
  const value=new TextEncoder().encode(`repairflow:visit:${visitId}`);const bytes=new Uint8Array(namespace.length+value.length);bytes.set(namespace);bytes.set(value,namespace.length);
  const digest=new Uint8Array(await crypto.subtle.digest('SHA-1',bytes));const uuid=digest.slice(0,16);uuid[6]=(uuid[6]&0x0f)|0x50;uuid[8]=(uuid[8]&0x3f)|0x80;
  const hex=Array.from(uuid,b=>b.toString(16).padStart(2,'0')).join('');return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = { 'Content-Type': 'application/json', ...init?.headers };
  return requestJson<T>(`${base}/api/v1${path}`, { ...init, headers });
}
async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const method = (init?.method || 'GET').toUpperCase();
  if (method === 'GET') {
    const existing = inFlightReads.get(url);
    if (existing) return existing as Promise<T>;
  }
  // A shared read cannot inherit one component's AbortSignal: unmounting that
  // component must not cancel the same request for another subscriber.
  const requestInit = method === 'GET' ? { ...init, signal: undefined } : init;
  const request = fetch(url, requestInit).then(async response => {
    if (!response.ok) {
      if (url.includes('/api/v1/')) {
        const statusMessage: Record<number, string> = { 404:'Session or record not found.', 409:'This session state no longer accepts that response.', 422:'The API rejected the submitted response.', 500:'The backend could not process this action.' };
        let detail = '';
        try { const body = await response.json() as { detail?: string | { msg?: string }[] }; detail = typeof body.detail === 'string' ? body.detail : body.detail?.map(item=>item.msg).filter(Boolean).join('; ') || ''; } catch { /* use status fallback */ }
        throw new ApiError(`${statusMessage[response.status] || `Request failed (${response.status})`}${detail ? ` ${detail}` : ''}`,response.status);
      }
      throw new Error(`Request failed (${response.status})`);
    }
    return response.json() as Promise<T>;
  });
  if (method === 'GET') {
    inFlightReads.set(url, request);
    void request.finally(() => { if (inFlightReads.get(url) === request) inFlightReads.delete(url); }).catch(() => undefined);
  }
  return request;
}
export type CallResponsePayload = { event_id:string; response_type:'dtmf'|'text'|'no_answer'|'slot_selection'; dtmf_input?:string; customer_input?:string; requested_slot_id?:number };
export type Dashboard = { schedule_date: string; statistics: { total_customers:number; total_visits:number; booked_visits:number; confirmed_visits:number; scheduled_visits:number; cancelled_visits:number; reschedule_requests:number; completed_visits:number; active_technicians:number; waiting_customers:number; pending_escalations:number; urgent_escalations:number; total_slots:number; available_slots:number }; technician_workload: { technician_id:number; technician_name:string; specialization:string; total_slots:number; assigned_slots:number; available_slots:number; utilization_percentage:number }[] };
export type Visit = { id:number; customer_id:number; appliance_type:string; problem_description:string|null; visit_date:string; preferred_slot:string|null; status:string; urgency:string; created_at:string };
export type Customer = { id:number; name:string; phone:string; address:string; landmark:string|null; preferred_language:string; do_not_call:boolean; created_at:string };
export type Technician = { id:number; name:string; phone:string; specialization:string; is_active:boolean; created_at:string };
export type QueueItem = { visit_id:number; customer_id:number; customer_name:string; phone:string; appliance_type:string; language:string };
export type CallState = { session_id:string; thread_id:string; visit_id:number; customer_id:number; customer_name:string; current_agent:string; workflow_status:string; next_action:string; intent:string; appointment_intent:string; agent_response:string; requires_human:boolean; human_task_id:number|null; urgency:string; extracted_details:Record<string,unknown>; available_slots:Record<string,unknown>[]; decision:string|null; decision_reason:string|null; conversation:{speaker:string;message:string;language:string}[] };
