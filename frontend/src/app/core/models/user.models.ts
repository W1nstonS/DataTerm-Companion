export interface UserRead {
  id: number;
  email: string;
  role: string;
  created_at: string;
}

export interface CursorPaginatedUsers {
  items: UserRead[];
  next_cursor: number | null;
  prev_cursor: number | null;
  has_more: boolean;
  total: number;
}

export interface UserCreate {
  email: string;
  password: string;
  role: string;
}

export interface SkillRead {
  skill_id: number;
  name: string;
  display_name: string;
  category: string;
  level: number;
}

export interface StatRead {
  stat_id: number;
  name: string;
  display_name: string;
  value: number;
}

export interface CharacterProfileRead {
  display_name: string | null;
  address: string | null;
  skills: SkillRead[];
  stats: StatRead[];
}

export interface SkillInput {
  skill_id: number;
  level: number;
}

export interface StatInput {
  stat_id: number;
  value: number;
}

export interface CharacterProfileUpdate {
  display_name?: string | null;
  address?: string | null;
  skills?: SkillInput[];
  stats?: StatInput[];
}

export interface PoliceDossierPublicRead {
  public_notes: string | null;
}

export interface PoliceDossierFullRead {
  public_notes: string | null;
  secret_notes: string | null;
}

export interface PoliceDossierUpdate {
  public_notes?: string | null;
  secret_notes?: string | null;
  secret_code?: string | null;
}

export interface PoliceDossierUnlock {
  code: string;
}

export interface PasswordChangeRequest {
  new_password: string;
}

export interface ConversationListItem {
  id: number;
  peer_id: number;
  peer_email: string;
  peer_display_name: string | null;
  last_message_text: string | null;
  last_message_at: string;
}

export interface MessageRead {
  id: number;
  sender_id: number | null;
  text: string | null;
  audio_path: string | null;
  created_at: string;
}

export interface ConversationDetail {
  id: number;
  peer_id: number;
  peer_email: string;
  peer_display_name: string | null;
  messages: MessageRead[];
}

export interface SendMessageRequest {
  text: string;
  generate_voice?: boolean;
}

export interface GMSendMessageRequest {
  as_user_id: number;
  text: string;
  generate_voice?: boolean;
}

export interface WsTicket {
  ticket: string;
  expires_in: number;
}

export interface WsNewMessage {
  type: 'new_message';
  conversation_id: number;
  message: MessageRead;
}

export interface WsTyping {
  type: 'typing';
  conversation_id: number;
  user_id: number;
  is_typing: boolean;
}

export interface ConversationRead {
  id: number;
  user1_id: number;
  user2_id: number;
  last_message_at: string;
}

export interface StartConversationRequest {
  email: string;
  text: string;
}

export interface GMStartConversationRequest {
  as_user_id: number;
  target_email: string;
  text: string;
  generate_voice?: boolean;
}

export interface FileUploadResponse {
  file_id: number;
  difficulty: number;
  original_name: string;
}

export interface DecryptRequest {
  mode: 'auto' | 'manual';
  roll_result?: number | null;
}


export interface MiniSiteListItem {
  id: number;
  address: string;
  slug: string;
  title: string;
}

export interface MiniSiteRead {
  id: number;
  address: string;
  slug: string;
  title: string;
  content_md: string;
}

export interface MiniSiteCreate {
  address: string;
  title: string;
  content_md?: string;
}

export interface MiniSiteUpdate {
  address?: string | null;
  title?: string | null;
  content_md?: string | null;
}

export interface InterfaceSlotRead {
  payload: Record<string, any>;
}

export interface InterfaceSlotUpdate {
  payload: Record<string, any>;
}

export interface WsSlotUpdated {
  type: 'slot_updated';
  user_id: number;
  payload: Record<string, any>;
}

export interface AppNotification {
  id: string;
  kind: 'message' | 'slot';
  title: string;
  body: string;
  route?: string;
  queryParams?: Record<string, any>;
  createdAt: number;
}
