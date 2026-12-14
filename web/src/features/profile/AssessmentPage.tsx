import { useState, type FormEvent } from "react";
import { Activity, MessageCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { PageHeading } from "../../components/ui";
import { api } from "../../lib/api-client";

export default function AssessmentPage() {
  return (
    <div className="container page">
      <PageHeading
        title="Đánh giá nguy cơ sức khỏe"
        description="Trao đổi với chuyên gia về các yếu tố nguy cơ cá nhân."
      />
      <div className="panel inline-cta">
        <MessageCircle size={27} aria-hidden="true" />
        <div>
          <h2>Trao đổi về nguy cơ sức khỏe</h2>
          <p>
            Kết quả từ các mô hình nghiên cứu hiện chỉ dùng để đánh giá kỹ
            thuật. Bạn có thể chuẩn bị thông tin và trao đổi trực tiếp với bác
            sĩ.
          </p>
        </div>
        <Link className="button button-primary" to="/dat-lich">
          Đặt lịch khám
        </Link>
        <Link className="button button-outline" to="/tu-van">
          Mở trợ lý sức khỏe
        </Link>
      </div>
    </div>
  );
}

export function ResearchAssessmentPage() {
  const [disease, setDisease] = useState("t2d");
  const [tier, setTier] = useState("single");
  const [fields, setFields] = useState<string[]>();
  const [result, setResult] = useState<{ model: string; score: number }>();
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = `/research/models/${disease}/${tier}`;

  async function prepare() {
    setBusy(true);
    setError("");
    setResult(undefined);
    try {
      setFields((await api<{ features: string[] }>(path)).features);
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function predict(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setResult(undefined);
    let features: unknown;
    try {
      features = JSON.parse(input);
    } catch {
      setError("Nhập một đối tượng JSON hợp lệ.");
      return;
    }
    setBusy(true);
    try {
      setResult(
        await api<{ model: string; score: number }>(path, { features }),
      );
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeading
        title="Kiểm thử mô hình ML"
        description="Chạy mô hình trên một hàng dữ liệu nghiên cứu đã qua tiền xử lý. Chỉ nhập bộ đặc trưng đã loại bỏ thông tin định danh."
      />
      <form className="admin-panel profile-form" onSubmit={predict}>
        <fieldset disabled={busy}>
          <div className="form-grid">
            <label>
              Mục tiêu mô hình
              <select
                value={disease}
                onChange={(event) => {
                  setDisease(event.target.value);
                  setFields(undefined);
                  setResult(undefined);
                }}
              >
                <option value="t2d">Đái tháo đường type 2</option>
                <option value="cvd">Tim mạch</option>
              </select>
            </label>
            <label>
              Bộ đặc trưng
              <select
                value={tier}
                onChange={(event) => {
                  setTier(event.target.value);
                  setFields(undefined);
                  setResult(undefined);
                }}
              >
                <option value="single">Một thời điểm</option>
                <option value="longitudinal">
                  Theo dõi qua các kỳ khảo sát
                </option>
              </select>
            </label>
          </div>
          <label>
            Đặc trưng đầu vào (JSON)
            <textarea
              rows={10}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={24000}
              required
            />
          </label>
          <div className="button-row">
            <button
              type="button"
              className="button button-outline"
              onClick={() => void prepare()}
            >
              Xem trường đầu vào
            </button>
            <button className="button button-primary" type="submit">
              <Activity size={17} aria-hidden="true" /> Chạy mô hình
            </button>
          </div>
        </fieldset>
        {busy && <p role="status">Đang chạy tác vụ ML…</p>}
        {error && (
          <p className="error-note" role="alert">
            {error}
          </p>
        )}
        {fields && (
          <details open>
            <summary>{fields.length} trường bắt buộc</summary>
            <p className="health-text">{fields.join(", ")}</p>
          </details>
        )}
        {result && (
          <p role="status">
            Mô hình {result.model} · Điểm đầu ra lớp 1:{" "}
            {result.score.toFixed(4)}.
          </p>
        )}
      </form>
    </>
  );
}
