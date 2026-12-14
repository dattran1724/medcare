"""Import the starter public catalog without replacing published entries."""

import argparse

from medcare_backend.clinic_api import Article, Catalog, DemoSchedule, SampleDoctor, Specialty, SpecialtyDetails, VisitPreparation
from medcare_backend.specialty_topics import CHILD_PREPARATION, PREPARATION, TOPICS
from medcare_backend.storage import StorageError, create_store

SPECIALTIES = [
    Specialty(
        id="general", name="Nội tổng quát",
        description="Khám các triệu chứng thường gặp ở người lớn, rà soát bệnh sử và định hướng đến chuyên khoa phù hợp khi cần.",
        details=SpecialtyDetails(
            audience="Người trưởng thành cần khám ban đầu hoặc theo dõi vấn đề nội khoa đã được ghi nhận.",
            visit_topics=["Trao đổi triệu chứng và diễn tiến", "Rà soát bệnh nền và thuốc đang dùng",
                          "Theo dõi bệnh nội khoa và định hướng khám chuyên sâu khi cần"],
            source_url="https://tamanhhospital.vn/chuyen-khoa/noi-tong-hop/",
            preparation=VisitPreparation(
                items=[
                    "Ghi vấn đề muốn trao đổi trước tiên, thời điểm bắt đầu và ảnh hưởng đến sinh hoạt.",
                    "Mang danh sách thuốc, thực phẩm bổ sung đang dùng và thông tin dị ứng nếu có.",
                    "Mang kết quả xét nghiệm, đơn thuốc hoặc giấy ra viện liên quan nếu đã có.",
                ],
                source_url="https://www.nia.nih.gov/health/medical-care-and-appointments/how-prepare-doctors-appointment",
            ),
        ),
    ),
    Specialty(
        id="cardiology", name="Tim mạch",
        description="Thăm khám và theo dõi các vấn đề về tim, huyết áp và các yếu tố nguy cơ tim mạch.",
        details=SpecialtyDetails(
            audience="Người cần trao đổi về huyết áp, nguy cơ tim mạch hoặc tái khám bệnh tim mạch đã được chẩn đoán.",
            visit_topics=["Đánh giá và theo dõi huyết áp", "Rà soát yếu tố nguy cơ tim mạch",
                          "Tái khám và xem lại kết quả đã có"],
            source_url="https://bvdaihoc.com.vn/chuyen-khoa/khoa-noi-tim-mach",
            preparation=VisitPreparation(
                items=[
                    "Mang bảng ghi huyết áp tại nhà nếu bạn đang theo dõi huyết áp.",
                    "Mang danh sách thuốc tim mạch, liều dùng và thời điểm uống hiện tại.",
                    "Mang đơn thuốc và kết quả tim mạch đã có để bác sĩ đối chiếu khi tái khám.",
                ],
                source_url="https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home",
            ),
        ),
    ),
    Specialty(
        id="respiratory", name="Hô hấp",
        description="Thăm khám các vấn đề về đường thở và phổi, bao gồm triệu chứng ho kéo dài và theo dõi bệnh hô hấp mạn tính.",
        details=SpecialtyDetails(
            audience="Người cần đánh giá vấn đề về đường thở hoặc tái khám bệnh hô hấp.",
            visit_topics=["Khai thác ho kéo dài và các triệu chứng hô hấp", "Theo dõi hen và bệnh phổi mạn tính",
                          "Trao đổi kết quả thăm khám hô hấp trước đó"],
            source_url="https://bvdaihoc.com.vn/chuyen-khoa/khoa-ho-hap",
            preparation=VisitPreparation(
                items=[
                    "Ghi triệu chứng xuất hiện từ khi nào, thường xảy ra lúc nào và ảnh hưởng ra sao đến sinh hoạt.",
                    "Mang thuốc hít đang dùng và danh sách các thuốc khác nếu có.",
                    "Mang kết quả khám, phim hoặc kết quả đo chức năng hô hấp trước đây nếu đã có.",
                ],
                source_url="https://www.boltonft.nhs.uk/services/respiratory/",
            ),
        ),
    ),
    Specialty(
        id="bones", name="Cơ xương khớp",
        description="Đánh giá đau khớp, đau cơ, đau lưng và tình trạng hạn chế vận động.",
        details=SpecialtyDetails(
            audience="Người cần đánh giá đau cơ, xương, khớp hoặc tình trạng hạn chế vận động.",
            visit_topics=["Đánh giá đau và cứng khớp", "Trao đổi về đau lưng hoặc đau cơ",
                          "Theo dõi bệnh cơ xương khớp đã được ghi nhận"],
            source_url="https://tamanhhospital.vn/chuyen-khoa/noi-co-xuong-khop/",
            preparation=VisitPreparation(
                items=[
                    "Ghi vị trí đau, thời điểm bắt đầu và động tác nào khiến bạn khó thực hiện.",
                    "Mang phiếu kết quả và phim chụp liên quan nếu đã có.",
                    "Ghi những thuốc hoặc phương pháp phục hồi đã thử và kết quả bạn nhận thấy.",
                ],
                source_url="https://roh.nhs.uk/services-information/musculoskeletal/musculoskeletal-peripheral-clinic-upper-and-lower-limb",
            ),
        ),
    ),
    Specialty(
        id="pediatrics", name="Nhi khoa",
        description="Thăm khám trẻ em, theo dõi tăng trưởng và trao đổi với phụ huynh về sức khỏe của trẻ.",
        details=SpecialtyDetails(
            audience="Trẻ em và cha mẹ hoặc người chăm sóc đi cùng.",
            visit_topics=["Trao đổi các vấn đề sức khỏe của trẻ", "Theo dõi tăng trưởng và dinh dưỡng",
                          "Tái khám theo hướng dẫn của bác sĩ"],
            source_url="https://tamanhhospital.vn/chuyen-khoa/nhi/",
            preparation=VisitPreparation(
                items=[
                    "Mang sổ theo dõi sức khỏe và tiêm chủng của trẻ nếu có.",
                    "Ghi những thay đổi bạn quan sát được ở trẻ và các câu hỏi muốn trao đổi.",
                    "Mang danh sách thuốc trẻ đang dùng, thông tin dị ứng và kết quả thăm khám liên quan.",
                ],
                source_url="https://www.uhbw.nhs.uk/p/your-outpatient-appointment/childrens-outpatient-appointments",
            ),
        ),
    ),
    Specialty(
        id="dermatology", name="Da liễu",
        description="Thăm khám các vấn đề thường gặp ở da, tóc và móng.",
        details=SpecialtyDetails(
            audience="Người cần khám hoặc theo dõi vấn đề về da, tóc hay móng.",
            visit_topics=["Đánh giá mụn, ngứa hoặc phát ban", "Trao đổi các thay đổi ở tóc và móng",
                          "Tái khám bệnh da liễu đã được ghi nhận"],
            source_url="https://tamanhhospital.vn/chuyen-khoa/da-lieu/",
            preparation=VisitPreparation(
                items=[
                    "Ghi vùng da bị ảnh hưởng, thời điểm bắt đầu và cách tình trạng thay đổi.",
                    "Chuẩn bị ảnh rõ nét nếu tổn thương xuất hiện từng đợt hoặc đã thay đổi trước buổi khám.",
                    "Ghi tên kem bôi, thuốc và sản phẩm chăm sóc đã dùng cùng phản ứng bạn nhận thấy.",
                ],
                source_url="https://www.aad.org/public/fad/how-to-select-a-derm",
            ),
        ),
    ),
]

SAMPLE_DOCTORS = [
    SampleDoctor(id="mau-an", name="Nguyễn Hoài An", specialty="general", title="Nội tổng quát",
                 description="Hồ sơ minh họa cho chuyên khoa Nội tổng quát trong đồ án Medcare.", portrait="an"),
    SampleDoctor(id="mau-linh", name="Trần Ngọc Linh", specialty="pediatrics", title="Nhi khoa",
                 description="Hồ sơ minh họa cho chuyên khoa Nhi trong đồ án Medcare.", portrait="linh"),
    SampleDoctor(id="mau-minh", name="Lê Nhật Minh", specialty="cardiology", title="Tim mạch",
                 description="Hồ sơ minh họa cho chuyên khoa Tim mạch trong đồ án Medcare.", portrait="minh"),
]

ARTICLES = [
    Article(
        id="chuan-bi-buoi-kham", title="Chuẩn bị gì trước buổi khám?", category="Đi khám",
        excerpt="Một danh sách ngắn giúp bác sĩ nắm rõ vấn đề bạn muốn trao đổi ngay từ đầu.",
        paragraphs=[
            "Ghi lại điều khiến bạn muốn đi khám, triệu chứng bắt đầu lúc nào và thay đổi ra sao. Nếu có nhiều vấn đề, hãy xếp theo mức độ bạn muốn trao đổi.",
            "Chuẩn bị danh sách thuốc, vitamin, thực phẩm bổ sung đang dùng và các dị ứng đã biết. Mang theo kết quả xét nghiệm hoặc giấy tờ điều trị trước đây nếu liên quan.",
            "Trước khi ra về, hỏi lại bước tiếp theo, khi nào cần tái khám và liên hệ ở đâu nếu cần làm rõ hướng dẫn.",
        ],
        source_url="https://medlineplus.gov/talkingwithyourdoctor.html",
    ),
    Article(
        id="bua-an-da-dang", title="Xây dựng bữa ăn đa dạng mỗi ngày", category="Dinh dưỡng",
        excerpt="Bắt đầu từ những thực phẩm quen thuộc và thay đổi từng bữa theo khả năng của bạn.",
        paragraphs=[
            "Thay đổi các loại rau, trái cây, ngũ cốc nguyên hạt và đậu trong tuần. Có thể phối hợp với cá, trứng hoặc các nguồn đạm phù hợp với khẩu phần của bạn.",
            "Ưu tiên thực phẩm ít chế biến, dùng nước lọc thay cho nước ngọt trong bữa ăn và giảm dần lượng muối, đường khi nấu.",
            "Nhu cầu dinh dưỡng thay đổi theo tuổi, mức vận động và tình trạng sức khỏe. Nếu đang theo một chế độ ăn điều trị, hãy trao đổi với chuyên gia trước khi điều chỉnh.",
        ],
        source_url="https://www.who.int/vietnam/news/fact-sheets/detail/healthy-diet",
    ),
    Article(
        id="van-dong-hang-ngay", title="Thêm vận động vào ngày bận rộn", category="Vận động",
        excerpt="Đi bộ, làm việc nhà hoặc di chuyển bằng xe đạp đều có thể góp phần tăng thời gian vận động.",
        paragraphs=[
            "Chọn một cách vận động phù hợp với lịch sinh hoạt, chẳng hạn đi bộ một quãng ngắn sau giờ làm hoặc đi bộ đến điểm dừng xe buýt.",
            "Nếu ít vận động, hãy bắt đầu ở mức bạn thấy phù hợp rồi tăng dần thời gian hoặc mức độ. Hạn chế ngồi lâu bằng cách đứng dậy và đi lại giữa các khoảng làm việc.",
            "Chọn hoạt động theo khả năng của cơ thể. Nếu đang điều trị một bệnh lý hoặc cần điều chỉnh việc tập luyện, hãy hỏi nhân viên y tế theo dõi cho bạn.",
        ],
        source_url="https://www.who.int/news-room/fact-sheets/detail/physical-activity",
    ),
    Article(
        id="rua-tay-dung-luc", title="Rửa tay đúng lúc, đúng cách", category="Phòng bệnh",
        excerpt="Biến việc rửa tay bằng xà phòng thành thói quen trước khi ăn và sau khi đi vệ sinh.",
        paragraphs=[
            "Rửa tay trước khi chuẩn bị đồ ăn hoặc ăn uống, sau khi đi vệ sinh và sau khi ho, hắt hơi hoặc xì mũi.",
            "Làm ướt tay bằng nước sạch, xoa xà phòng vào lòng bàn tay, mu bàn tay, kẽ ngón và quanh móng. Chà tay ít nhất 20 giây, sau đó xả sạch và lau khô.",
        ],
        source_url="https://www.cdc.gov/clean-hands/about/index.html",
    ),
]


def seed_clinic(store, *, demo_booking=False):
    entries = {"specialties": SPECIALTIES, "articles": ARTICLES, "sample_doctors": SAMPLE_DOCTORS}
    with store.transaction():
        catalog = Catalog.model_validate(store.get("clinic_catalog", ("published",), {}))
        existing_specialties = {item.id for item in catalog.specialties}
        added = {}
        for field, records in entries.items():
            existing = getattr(catalog, field)
            ids = {record.id for record in existing}
            new = [record for record in records if record.id not in ids]
            existing.extend(new)
            added[field] = len(new)
        starters = {item.id: item.details for item in SPECIALTIES}
        updated = 0
        for item in catalog.specialties:
            starter = starters.get(item.id)
            if starter is None:
                continue
            before = item.details.model_dump() if item.details else None
            if item.id not in existing_specialties or "details" not in item.model_fields_set:
                item.details = starter.model_copy(deep=True)
            details = item.details
            if details is None:
                continue
            if "topics" not in details.model_fields_set:
                details.topics = TOPICS[item.id]
            else:
                defaults = {topic.id: topic for topic in TOPICS[item.id]}
                for topic in details.topics:
                    default = defaults.get(topic.id)
                    if (topic.assessment is None and default
                            and topic.model_dump(exclude={"assessment"}) ==
                            default.model_dump(exclude={"assessment"})):
                        topic.assessment = default.assessment.copy()
            if "preparation" not in details.model_fields_set:
                details.preparation = starter.preparation.model_copy(deep=True)
            if details.preparation and details.preparation.source_url == starter.preparation.source_url:
                url = CHILD_PREPARATION if item.id == "pediatrics" else PREPARATION
                details.preparation = VisitPreparation(items=details.preparation.items, source_url=url)
            if item.id in existing_specialties and before != details.model_dump():
                updated += 1
        added["specialty_details"] = updated
        if demo_booking:
            added["demo_schedule"] = int(catalog.demo_schedule is None)
            if catalog.demo_schedule is None:
                catalog.demo_schedule = DemoSchedule(
                    doctor_id="mau-an", days=[1, 3, 5], times=["08:30", "09:30", "14:00"],
                )
        if any(added.values()):
            catalog.revision += 1
            data = Catalog.model_validate(catalog.model_dump()).model_dump(mode="json")
            store.put("clinic_catalog", ("published",), data)
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo-booking", action="store_true", help="Publish explicitly labeled test slots.")
    args = parser.parse_args()
    store = create_store()
    try:
        added = seed_clinic(store, demo_booking=args.demo_booking)
    except StorageError as error:
        raise SystemExit(str(error)) from None
    finally:
        store.close()
    print(f"Storage: {store.backend}. Added: {added}")


if __name__ == "__main__":
    main()
