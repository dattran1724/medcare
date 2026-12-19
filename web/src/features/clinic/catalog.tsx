import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  Activity,
  Bone,
  Brain,
  Baby,
  HeartPulse,
  ScanFace,
  Stethoscope,
  Wind,
} from "lucide-react";
import { api } from "../../lib/api-client";

export type VisitPreparation = {
  items: string[];
  source_url?: string | null;
};

export type SpecialtyTopic = {
  id: string;
  title: string;
  summary: string;
  assessment?: string[] | null;
  questions: string[];
  preparation: string[];
  source_url: string;
};

type Specialty = {
  id: string;
  name: string;
  description: string;
  price: number | null;
  location?: string | null;
  details?: {
    audience: string;
    visit_topics: string[];
    source_url?: string | null;
    preparation?: VisitPreparation | null;
    topics?: SpecialtyTopic[];
  } | null;
};
export type ProfileMilestone = {
  period: string;
  title: string;
  organization?: string | null;
  description?: string | null;
};

export type Doctor = {
  id: string;
  name: string;
  specialty: string;
  title: string;
  description: string;
  experience: string;
  position?: string | null;
  department?: string | null;
  profile_source_url?: string | null;
  visit_process?: string[];
  visit_preparation?: string[];
  training_history?: ProfileMilestone[];
  career_history?: ProfileMilestone[];
  focus_areas?: string[];
  patient_groups?: string[];
  qualifications?: string[];
  work_history?: string[];
  portrait_url?: string | null;
  accepts_booking?: boolean;
  is_sample?: boolean;
  sample_profile_id?: string;
  is_demo_booking?: boolean;
  demo_days?: number[];
  portrait?: "an" | "linh" | "minh";
};
export type Article = {
  id: string;
  title: string;
  category: string;
  excerpt: string;
  paragraphs: string[];
  source_url?: string | null;
};
export type Catalog = {
  specialties: Specialty[];
  doctors: Doctor[];
  articles: Article[];
};
export type ClinicEditor = Omit<Catalog, "doctors"> & {
  revision: number;
  demo_schedule?: { doctor_id: string; days: number[]; times: string[] } | null;
  doctors: (Omit<Doctor, "id" | "name"> & {
    email: string;
    days: number[];
    times: string[];
    date_overrides?: Record<string, string[]>;
  })[];
};

const empty: Catalog = { specialties: [], doctors: [], articles: [] };
const style = new Map<string, [typeof Stethoscope, string]>([
  ["general", [Stethoscope, "teal"]],
  ["cardiology", [HeartPulse, "rose"]],
  ["neurology", [Brain, "violet"]],
  ["respiratory", [Wind, "blue"]],
  ["bones", [Bone, "amber"]],
  ["endocrine", [Activity, "teal"]],
  ["pediatrics", [Baby, "amber"]],
  ["dermatology", [ScanFace, "rose"]],
]);
const context = createContext({ ...empty, loading: true, error: "" });

export function ClinicCatalogProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState({ ...empty, loading: true, error: "" });
  useEffect(() => {
    const controller = new AbortController();
    api<Catalog>("/clinic/catalog", undefined, controller.signal)
      .then((catalog) => {
        if (!controller.signal.aborted)
          setState({ ...catalog, loading: false, error: "" });
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setState({
            ...empty,
            loading: false,
            error: "Chưa tải được danh mục phòng khám.",
          });
      });
    return () => controller.abort();
  }, []);
  return <context.Provider value={state}>{children}</context.Provider>;
}

export function useClinicCatalog() {
  const catalog = useContext(context);
  const bookableDoctors = catalog.doctors.filter(
    (doctor) =>
      doctor.accepts_booking !== false &&
      (!doctor.is_sample || doctor.is_demo_booking === true),
  );
  return {
    ...catalog,
    bookableDoctors,
    specialties: catalog.specialties.map((item) => {
      const [icon, color] = style.get(item.id) ?? [Stethoscope, "teal"];
      return { ...item, icon, color };
    }),
  };
}
