import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  ConversationDetail,
  ConversationListItem,
  ConversationRead,
  GMSendMessageRequest,
  MessageRead,
  SendMessageRequest
} from '../models/user.models';

@Injectable({ providedIn: 'root' })
export class MessagesService {
  private http = inject(HttpClient);

  listMyConversations(): Observable<ConversationListItem[]> {
    return this.http.get<ConversationListItem[]>('/api/messages/conversations');
  }

  getMyConversation(id: number): Observable<ConversationDetail> {
    return this.http.get<ConversationDetail>(`/api/messages/conversations/${id}`);
  }

  sendMessage(conversationId: number, payload: SendMessageRequest): Observable<MessageRead> {
    return this.http.post<MessageRead>(`/api/messages/conversations/${conversationId}`, payload);
  }

  listUserConversationsAsGm(userId: number): Observable<ConversationListItem[]> {
    return this.http.get<ConversationListItem[]>(`/api/messages/as-gm/users/${userId}/conversations`);
  }

  getConversationAsGm(userId: number, conversationId: number): Observable<ConversationDetail> {
    return this.http.get<ConversationDetail>(`/api/messages/as-gm/users/${userId}/conversations/${conversationId}`);
  }

  sendMessageAsGm(conversationId: number, payload: GMSendMessageRequest): Observable<MessageRead> {
    return this.http.post<MessageRead>(`/api/messages/as-gm/conversations/${conversationId}/messages`, payload);
  }
  startConversation(payload: { email: string; text: string }): Observable<ConversationRead> {
    return this.http.post<ConversationRead>('/api/messages/conversations', payload);
  }

  startConversationAsGm(payload: { as_user_id: number; target_email: string; text: string; generate_voice?: boolean }): Observable<ConversationRead> {
    return this.http.post<ConversationRead>('/api/messages/as-gm/conversations', payload);
  }
  getMessageAudio(messageId: number): Observable<Blob> {
    return this.http.get(`/api/messages/messages/${messageId}/audio`, { responseType: 'blob' });
  }
}
