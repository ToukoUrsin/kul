export type Status = "accept" | "resolved" | "review" | "abstain" | "text";
export type Cell = { col: number; value: number | string | null; status: Status; why?: string; reads?: (number | string | null)[]; lp?: number };
export type RowNote = { sums: { target: number; from: number; to: number; sum: number; printed: number }[]; differ: { col: number; reads?: (number | string | null)[] }[] };
export type Row = { key: string; cells: Cell[]; band?: number | null; y?: [number, number] | null; note?: RowNote | null };
export type Sheet = {
  id: string; title: string; place: string; election: string; page: number; source_url: string; source_name: string;
  image: string; width: number; height: number; ncols: number; headers?: string[];
  rows: Row[]; bands: [number, number][]; equations: [number, number][];
  synthetic?: string; note?: string;
  stats: { numbers: number; accept: number; resolved: number; review: number; abstain: number };
};
export type SheetCard = { id: string; title: string; place: string; election: string; thumb: string; stats: Sheet["stats"]; synthetic?: string };
