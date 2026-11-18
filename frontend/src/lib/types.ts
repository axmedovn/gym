export interface Admin {
  id: string;
  username: string;
  full_name: string;
  role: 'OWNER' | 'RECEPTION';
  is_active: boolean;
  created_at: string;
}

export interface Member {
  id: string;
  full_name: string;
  phone: string;
  photo_url: string | null;
  device_user_id: string | null;
  status: 'ACTIVE' | 'FROZEN' | 'EXPIRED' | 'BLOCKED';
  is_inside?: boolean;
  last_entry_at?: string | null;
  sync_status?: string;
  created_at: string;
  updated_at: string;
}

export interface OccupancyMember {
  id: string;
  full_name: string;
  phone: string;
  photo_url: string | null;
  device_user_id: string | null;
  last_entry_at: string | null;
  duration_minutes: number;
  tariff_name: string;
}

export interface OccupancyData {
  current_count: number;
  capacity_limit: number;
  members: OccupancyMember[];
}

export interface Tariff {
  id: string;
  name: string;
  type: 'UNLIMITED_DAYS' | 'LIMITED_VISITS';
  duration_days: number;
  visit_limit: number | null;
  price: string;
  is_active: boolean;
  created_at: string;
}

export interface Subscription {
  id: string;
  member_id: string;
  tariff_id: string;
  start_date: string;
  end_date: string;
  remaining_visits: number | null;
  is_active: boolean;
  discount_percent: number;
  paid_amount: number;
  payment_method: string;
  created_at: string;
  freezes: Freeze[];
  // Enriched by API
  tariff_name?: string;
  tariff_price?: string;
  created_by_admin_id?: string | null;
  created_by_admin_name?: string | null;
}

export interface Freeze {
  id: string;
  subscription_id: string;
  start_date: string;
  end_date: string;
  days_count: number;
  status: 'ACTIVE' | 'COMPLETED';
  created_at: string;
}

export interface AccessLog {
  id: string;
  timestamp: string;
  direction: 'IN' | 'OUT' | 'UNKNOWN';
  device_id: string;
  event_type:
    | 'FACE_VERIFIED' | 'MANUAL_BUTTON' | 'DENIED_EXPIRED' | 'DENIED_UNKNOWN'
    | 'MANUAL_VISIT_ADD' | 'SUBSCRIPTION_CREATED' | 'SUBSCRIPTION_DELETED'
    | 'SUBSCRIPTION_FROZEN' | 'SUBSCRIPTION_UNFROZEN' | 'SUBSCRIPTION_UPDATED'
    | 'MEMBER_CREATED' | 'MEMBER_UPDATED' | 'MEMBER_DELETED' | 'MEMBER_BLOCKED'
    | 'MEMBER_UNBLOCKED' | 'TARIFF_CREATED' | 'TARIFF_UPDATED' | 'TARIFF_DELETED'
    | 'AUTO_CHECKOUT' | 'MANUAL_CHECKOUT';
  member_id: string | null;
  snapshot_url: string | null;
  admin_on_duty_id: string | null;
  note: string | null;
  member_name?: string;
  admin_name?: string;
}

export interface LiveEvent {
  type: 'access_event' | 'manual_open_alert' | 'ping' | 'occupancy_update' | 'subscription_created' | 'subscription_cancelled' | 'visits_added' | 'hardware_sync_event';
  event_type?: string;
  direction?: string;
  timestamp: string;
  snapshot_url?: string | null;
  member?: {
    id: string;
    full_name: string;
    photo_url: string | null;
    status: string;
    is_inside?: boolean;
    end_date: string | null;
    remaining_visits: number | null;
  } | null;
  occupancy?: {
    current_count: number;
    capacity_limit: number;
  };
  current_count?: number;
  action?: string;
  member_id?: string;
  member_name?: string;
  tariff_name?: string;
  paid_amount?: number;
  payment_method?: string;
  created_by_admin?: string;
  duration_minutes?: number;
  admin_name?: string;
  log_id?: string;
  priority?: string;
}
