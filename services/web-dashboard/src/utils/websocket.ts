import { io, Socket } from 'socket.io-client';
import { Zone, Alert } from '@/types';

class WebSocketService {
  private socket: Socket | null = null;
  private callbacks: Map<string, Function[]> = new Map();

  connect(token: string) {
    if (this.socket?.connected) {
      return;
    }

    this.socket = io(process.env.NEXT_PUBLIC_API_GATEWAY_URL || 'http://localhost:8009', {
      auth: {
        token,
      },
    });

    this.socket.on('connect', () => {
      console.log('WebSocket connected');
    });

    this.socket.on('disconnect', () => {
      console.log('WebSocket disconnected');
    });

    this.socket.on('zone_update', (data: { zone_id: string; zone: Zone }) => {
      this.emit('zone_update', data);
    });

    this.socket.on('new_alert', (alert: Alert) => {
      this.emit('new_alert', alert);
    });

    this.socket.on('prediction_update', (data: { zone_id: string; prediction: any }) => {
      this.emit('prediction_update', data);
    });
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
  }

  on(event: string, callback: Function) {
    if (!this.callbacks.has(event)) {
      this.callbacks.set(event, []);
    }
    this.callbacks.get(event)!.push(callback);
  }

  off(event: string, callback: Function) {
    const callbacks = this.callbacks.get(event);
    if (callbacks) {
      const index = callbacks.indexOf(callback);
      if (index > -1) {
        callbacks.splice(index, 1);
      }
    }
  }

  private emit(event: string, data: any) {
    const callbacks = this.callbacks.get(event);
    if (callbacks) {
      callbacks.forEach(callback => callback(data));
    }
  }

  subscribeToZone(zoneId: string) {
    if (this.socket) {
      this.socket.emit('subscribe_zone', { zone_id: zoneId });
    }
  }

  unsubscribeFromZone(zoneId: string) {
    if (this.socket) {
      this.socket.emit('unsubscribe_zone', { zone_id: zoneId });
    }
  }
}

export const websocketService = new WebSocketService();