// Hotel reports (read-only). Financial endpoints need REPORT_VIEW; operational
// ones need REPORT_OPERATIONAL — the backend enforces both.

import { apiGet } from "./api";

export interface PaymentSplit {
  cash_total: string;
  card_total: string;
  qpay_total: string;
  revenue_total: string;
}

export interface DailySummary {
  hotel_id: string;
  date: string;
  check_ins: number;
  check_outs: number;
  payments: PaymentSplit;
}

export interface RevenueDay {
  date: string;
  cash_total: string;
  card_total: string;
  qpay_total: string;
  revenue_total: string;
}

export interface RevenueReport {
  hotel_id: string;
  start: string;
  end: string;
  days: RevenueDay[];
  totals: PaymentSplit;
}

export interface TaskCompletion {
  pending: number;
  in_progress: number;
  completed: number;
  cancelled: number;
  total: number;
  completion_rate: number;
}

export interface RoomReadiness {
  total: number;
  ready: number;
  not_ready: number;
  dirty: number;
  cleaning_in_progress: number;
  maintenance: number;
  minibar_missing: number;
}

export interface HousekeepingReport {
  hotel_id: string;
  task_completion: TaskCompletion;
  room_readiness: RoomReadiness;
}

export interface MinibarProductSales {
  item_id: string;
  name: string | null;
  quantity_sold: number;
  amount_sold: string;
}

export interface MinibarSalesReport {
  hotel_id: string;
  top_products: MinibarProductSales[];
  stock_movement: {
    item_id: string;
    name: string | null;
    current_stock: number;
    quantity_sold: number;
    amount_sold: string;
  }[];
}

export interface RoomTypeDemand {
  room_type_id: string;
  name: string | null;
  stay_count: number;
}

export interface PopularRoomsReport {
  hotel_id: string;
  most_demanded_room_types: RoomTypeDemand[];
  most_occupied_rooms: { room_id: string; room_number: string; stay_count: number }[];
}

const base = (hotelId: string) => `/api/v1/hotels/${hotelId}/reports`;

export function dailySummary(hotelId: string, date?: string): Promise<DailySummary> {
  return apiGet<DailySummary>(`${base(hotelId)}/daily-summary${date ? `?date=${date}` : ""}`);
}

export function revenue(hotelId: string): Promise<RevenueReport> {
  return apiGet<RevenueReport>(`${base(hotelId)}/revenue`);
}

export function housekeeping(hotelId: string): Promise<HousekeepingReport> {
  return apiGet<HousekeepingReport>(`${base(hotelId)}/housekeeping`);
}

export function minibarSales(hotelId: string): Promise<MinibarSalesReport> {
  return apiGet<MinibarSalesReport>(`${base(hotelId)}/minibar-sales`);
}

export function popularRooms(hotelId: string): Promise<PopularRoomsReport> {
  return apiGet<PopularRoomsReport>(`${base(hotelId)}/popular-rooms`);
}
