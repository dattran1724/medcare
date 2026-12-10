import {
  Activity,
  Bone,
  Brain,
  HeartPulse,
  Stethoscope,
  Wind,
} from "lucide-react";

export const specialties = [
  {
    id: "general",
    name: "Nội tổng quát",
    icon: Stethoscope,
    description: "Điểm bắt đầu cho những vấn đề sức khỏe thường gặp.",
    price: 250000,
    color: "teal",
  },
  {
    id: "cardiology",
    name: "Tim mạch",
    icon: HeartPulse,
    description: "Quan tâm đến trái tim và sức khỏe mạch máu.",
    price: 350000,
    color: "rose",
  },
  {
    id: "neurology",
    name: "Thần kinh",
    icon: Brain,
    description: "Tư vấn các vấn đề đau đầu, giấc ngủ và thần kinh.",
    price: 350000,
    color: "violet",
  },
  {
    id: "respiratory",
    name: "Hô hấp",
    icon: Wind,
    description: "Chăm sóc sức khỏe phổi và đường hô hấp.",
    price: 300000,
    color: "blue",
  },
  {
    id: "bones",
    name: "Cơ xương khớp",
    icon: Bone,
    description: "Đồng hành cùng khả năng vận động của bạn.",
    price: 300000,
    color: "amber",
  },
  {
    id: "endocrine",
    name: "Nội tiết",
    icon: Activity,
    description: "Theo dõi chuyển hóa và những bệnh lý nội tiết.",
    price: 300000,
    color: "teal",
  },
];

export const doctors = [
  {
    id: "linh",
    name: "Nguyễn Hoài Linh",
    specialty: "general",
    title: "Bác sĩ Nội tổng quát",
    image: "/doctor-linh.jpg",
    experience: "10 năm kinh nghiệm",
    description:
      "Tập trung vào chăm sóc ban đầu, lắng nghe bệnh sử và xây dựng kế hoạch theo dõi phù hợp với từng người bệnh.",
  },
  {
    id: "minh",
    name: "Trần Quang Minh",
    specialty: "cardiology",
    title: "Bác sĩ Tim mạch",
    image: "/doctor-minh.jpg",
    experience: "12 năm kinh nghiệm",
    description:
      "Quan tâm đến dự phòng tim mạch, quản lý huyết áp và đồng hành cùng người bệnh trong quá trình theo dõi lâu dài.",
  },
  {
    id: "an",
    name: "Lê Minh An",
    specialty: "neurology",
    title: "Bác sĩ Thần kinh",
    image: "/doctor-an.jpg",
    experience: "8 năm kinh nghiệm",
    description:
      "Tiếp cận từng vấn đề thần kinh từ bệnh sử, thăm khám và các thông tin liên quan trước khi đưa ra hướng tư vấn.",
  },
];

export const articles = [
  {
    id: "prepare",
    category: "Đi khám chủ động",
    title: "Chuẩn bị gì trước một buổi tư vấn sức khỏe?",
    excerpt:
      "Một vài thông tin sẵn có sẽ giúp bạn trao đổi với bác sĩ dễ dàng hơn.",
    image: "/article-prepare.jpg",
    minutes: 4,
    paragraphs: [
      "Ghi lại vấn đề bạn muốn trao đổi, thời điểm bắt đầu và những thay đổi bạn đã nhận thấy. Mang theo kết quả khám hoặc xét nghiệm trước đây nếu có.",
      "Chuẩn bị danh sách thuốc và thực phẩm bổ sung đang dùng, thông tin dị ứng và các bệnh đã được bác sĩ chẩn đoán.",
      "Bạn có thể viết trước các câu hỏi muốn hỏi bác sĩ và ghi lại những hướng dẫn sau buổi tư vấn. Nội dung này là hướng dẫn chuẩn bị, không thay thế đánh giá y khoa.",
    ],
  },
  {
    id: "journal",
    category: "Theo dõi sức khỏe",
    title: "Nhật ký sức khỏe: bắt đầu từ những điều nhỏ",
    excerpt:
      "Ghi nhận đều đặn giúp bạn nhớ chính xác hơn khi cần trao đổi với bác sĩ.",
    image: "/article-journal.jpg",
    minutes: 3,
    paragraphs: [
      "Chọn những thông tin có ích với mục đích theo dõi của bạn thay vì cố ghi lại mọi thứ. Ví dụ: ngày giờ, triệu chứng và điều bạn đang làm lúc đó.",
      "Phân biệt điều bạn tự quan sát được với chẩn đoán được bác sĩ xác nhận. Khi lưu kết quả đo, giữ nguyên đơn vị và thời gian đo.",
      "Trao đổi với bác sĩ để biết nên theo dõi chỉ số nào và theo dõi trong bao lâu. Không tự điều chỉnh thuốc chỉ dựa vào nhật ký.",
    ],
  },
  {
    id: "questions",
    category: "Hiểu về tư vấn AI",
    title: "Tư vấn AI và bác sĩ cùng hỗ trợ bạn như thế nào?",
    excerpt: "Hiểu vai trò của từng bước để sử dụng dịch vụ đúng với nhu cầu.",
    image: "/article-ai.jpg",
    minutes: 5,
    paragraphs: [
      "Trợ lý AI tiếp nhận những thông tin bạn chia sẻ và có thể hỏi thêm để làm rõ. Kết quả trao đổi được lưu trong ca tư vấn.",
      "Khi cần, bạn có thể yêu cầu gặp bác sĩ. Bác sĩ có thể xem lại lịch sử và bản tóm tắt để tiếp nối cuộc trao đổi.",
      "Một số vấn đề cần thăm khám trực tiếp và xét nghiệm. AI không xác nhận chẩn đoán và không thay thế bác sĩ. Trong tình huống khẩn cấp, cần tìm hỗ trợ y tế trực tiếp.",
    ],
  },
];
