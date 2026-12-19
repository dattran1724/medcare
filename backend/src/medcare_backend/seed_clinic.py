"""Import the starter public catalog without replacing published entries."""

import argparse

from medcare_backend.clinic_api import (
    Article, Catalog, DemoSchedule, DoctorProfile, SampleDoctor, Specialty, SpecialtyDetails, VisitPreparation,
)
from medcare_backend.doctor_profile_examples import PROFILE_EXAMPLES
from medcare_backend.health_guides import HEALTH_GUIDES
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
    SampleDoctor(
        id='mau-an', name='Nguyễn Hoài An', specialty='general', title='Nội tổng quát',
        portrait='an',
        description='Tiếp cận ban đầu các vấn đề nội khoa ở người lớn và theo dõi bệnh mạn. Buổi khám chú trọng diễn tiến triệu chứng, thuốc đang sử dụng và kết quả khám trước đó để làm rõ bước theo dõi tiếp theo.',
        focus_areas=[
            'Khám ban đầu khi có triệu chứng nội khoa chưa rõ nguyên nhân',
            'Theo dõi bệnh nội khoa mạn tính',
            'Rà soát đơn thuốc và kết quả khám cũ',
        ],
        patient_groups=['Người trưởng thành đi khám lần đầu hoặc tái khám nội khoa'],
        qualifications=['Đào tạo bác sĩ y khoa và chuyên khoa Nội khoa'],
        work_history=['Khám ngoại trú nội khoa, theo dõi bệnh mạn và phối hợp chuyển khám chuyên khoa'],
    ),
    SampleDoctor(
        id='mau-linh', name='Trần Ngọc Linh', specialty='pediatrics', title='Nhi khoa',
        portrait='linh',
        description='Khám nhi ngoại trú, trao đổi với gia đình về triệu chứng hô hấp và tiêu hóa thường gặp. Khi tái khám, bác sĩ đối chiếu diễn tiến, khả năng ăn uống và sinh hoạt của trẻ.',
        focus_areas=[
            'Ho và triệu chứng đường thở ở trẻ',
            'Rối loạn tiêu hóa thường gặp ở trẻ',
            'Tái khám sau đợt bệnh',
        ],
        patient_groups=['Trẻ em đến khám cùng cha mẹ hoặc người chăm sóc'],
        qualifications=['Đào tạo bác sĩ y khoa và chuyên khoa Nhi khoa'],
        work_history=['Khám nhi ngoại trú và hướng dẫn gia đình theo dõi triệu chứng sau buổi khám'],
    ),
    SampleDoctor(
        id='mau-minh', name='Lê Nhật Minh', specialty='cardiology', title='Tim mạch',
        portrait='minh',
        description='Tập trung theo dõi huyết áp, nguy cơ tim mạch và những thay đổi giữa các lần tái khám. Bác sĩ xem lại các số đo tại nhà và kết quả đã có để hỗ trợ kế hoạch theo dõi.',
        focus_areas=[
            'Tăng huyết áp',
            'Rà soát nguy cơ tim mạch',
            'Tái khám bệnh tim mạch đã được chẩn đoán',
        ],
        patient_groups=['Người trưởng thành cần đánh giá huyết áp hoặc theo dõi bệnh tim mạch'],
        qualifications=['Đào tạo bác sĩ y khoa và Nội Tim mạch'],
        work_history=['Khám ngoại trú tim mạch, theo dõi huyết áp và đối chiếu hồ sơ điều trị'],
    ),
    SampleDoctor(
        id='mau-ha', name='Phạm Thu Hà', specialty='general', title='Nội tổng quát',
        description='Chú trọng rà soát bệnh sử ở người có nhiều vấn đề sức khỏe đồng thời. Buổi khám có thể tập trung đối chiếu danh sách thuốc, kết quả xét nghiệm và thay đổi từ lần khám gần nhất.',
        focus_areas=[
            'Tái khám nội khoa định kỳ',
            'Rà soát thuốc đang dùng',
            'Trao đổi về kết quả xét nghiệm đã có',
        ],
        patient_groups=['Người trưởng thành có nhiều bệnh nền hoặc đang dùng nhiều thuốc'],
        qualifications=['Đào tạo bác sĩ y khoa và Nội khoa'],
        work_history=['Theo dõi bệnh mạn tại phòng khám ngoại trú và phối hợp quản lý hồ sơ điều trị'],
    ),
    SampleDoctor(
        id='mau-huy', name='Võ Đức Huy', specialty='cardiology', title='Tim mạch',
        description='Tập trung tìm hiểu triệu chứng hồi hộp và diễn tiến bệnh tim đã được theo dõi. Bác sĩ đối chiếu nhật ký triệu chứng, điện tâm đồ và hồ sơ cũ nếu người bệnh đã có.',
        focus_areas=[
            'Đánh giá hồi hộp hoặc cảm giác nhịp tim bất thường',
            'Theo dõi rối loạn nhịp đã được chẩn đoán',
            'Trao đổi về kết quả điện tâm đồ đã có',
        ],
        patient_groups=['Người trưởng thành khám lần đầu hoặc tái khám tim mạch'],
        qualifications=['Đào tạo bác sĩ y khoa và Nội Tim mạch'],
        work_history=['Khám ngoại trú tim mạch và theo dõi triệu chứng liên quan nhịp tim'],
    ),
    SampleDoctor(
        id='mau-khanh', name='Bùi Hoàng Khánh', specialty='respiratory', title='Hô hấp',
        description='Đánh giá triệu chứng đường thở theo diễn tiến, tiếp xúc khói thuốc và ảnh hưởng đến sinh hoạt. Khi tái khám hen hoặc bệnh phổi mạn, bác sĩ có thể xem lại cách dùng dụng cụ hít.',
        focus_areas=[
            'Ho kéo dài ở người lớn',
            'Theo dõi hen và bệnh phổi tắc nghẽn mạn tính',
            'Đối chiếu kết quả đo chức năng hô hấp đã có',
        ],
        patient_groups=['Người trưởng thành khám hoặc tái khám bệnh hô hấp'],
        qualifications=['Đào tạo bác sĩ y khoa và Nội Hô hấp'],
        work_history=['Khám hô hấp ngoại trú và theo dõi bệnh đường thở mạn tính'],
    ),
    SampleDoctor(
        id='mau-yen', name='Đặng Ngọc Yến', specialty='bones', title='Cơ xương khớp',
        description='Đánh giá đau và hạn chế vận động dựa trên vị trí, diễn tiến và ảnh hưởng đến công việc hoặc sinh hoạt. Khi tái khám, bác sĩ xem lại các kết quả đã có và thay đổi kể từ lần khám trước.',
        focus_areas=[
            'Đau hoặc cứng khớp',
            'Đau lưng và hạn chế vận động',
            'Theo dõi sức khỏe xương',
        ],
        patient_groups=['Người trưởng thành gặp vấn đề về cơ, xương, khớp hoặc vận động'],
        qualifications=['Đào tạo bác sĩ y khoa và Nội Cơ xương khớp'],
        work_history=['Khám cơ xương khớp ngoại trú và đánh giá hạn chế vận động'],
    ),
    SampleDoctor(
        id='mau-thao', name='Ngô Phương Thảo', specialty='pediatrics', title='Nhi khoa',
        description='Theo dõi tăng trưởng và thói quen ăn uống của trẻ qua các lần khám. Bác sĩ sử dụng những số đo đã ghi và trao đổi với gia đình về các khó khăn trong bữa ăn.',
        focus_areas=[
            'Theo dõi cân nặng và chiều cao',
            'Đánh giá khó khăn trong ăn uống',
            'Tái khám tăng trưởng và dinh dưỡng',
        ],
        patient_groups=['Trẻ em có nhu cầu theo dõi tăng trưởng và người chăm sóc đi cùng'],
        qualifications=['Đào tạo bác sĩ y khoa và Nhi khoa, định hướng dinh dưỡng nhi'],
        work_history=['Theo dõi tăng trưởng tại phòng khám nhi và trao đổi dinh dưỡng với gia đình'],
    ),
    SampleDoctor(
        id='mau-lam', name='Đỗ Thanh Lâm', specialty='dermatology', title='Da liễu',
        description='Khám các vấn đề thường gặp ở da, tóc và móng. Bác sĩ hỏi về thời điểm xuất hiện, sản phẩm đã sử dụng và có thể đối chiếu ảnh cũ nếu tổn thương thay đổi theo từng đợt.',
        focus_areas=[
            'Mụn và theo dõi đáp ứng điều trị',
            'Ngứa, phát ban và viêm da tái diễn',
            'Thay đổi ở tóc, da đầu và móng',
        ],
        patient_groups=['Người cần khám da liễu lần đầu hoặc tái khám'],
        qualifications=['Đào tạo bác sĩ y khoa và chuyên khoa Da liễu'],
        work_history=['Khám da liễu ngoại trú và theo dõi thay đổi của tổn thương da khi tái khám'],
    ),
]


SAMPLE_DOCTORS = [
    SampleDoctor.model_validate(doctor.model_dump() | PROFILE_EXAMPLES[doctor.id])
    for doctor in SAMPLE_DOCTORS
]


LEGACY_ARTICLES = [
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
    entries = {"specialties": SPECIALTIES, "articles": HEALTH_GUIDES, "sample_doctors": SAMPLE_DOCTORS}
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
        previous_articles = {item.id: item for item in LEGACY_ARTICLES}
        new_articles = {item.id: item for item in HEALTH_GUIDES}
        for index, article in enumerate(catalog.articles):
            if article == previous_articles.get(article.id):
                catalog.articles[index] = new_articles[article.id]
                added["articles"] += 1
        templates = {item.id: item for item in SAMPLE_DOCTORS}
        profile_fields = set(DoctorProfile.model_fields)
        for index, sample in enumerate(catalog.sample_doctors):
            template = templates.get(sample.id)
            if not template or sample.specialty != template.specialty:
                continue
            starter_description = (
                f"Hồ sơ minh họa cho chuyên khoa {sample.title.removesuffix(' khoa')} trong đồ án Medcare."
            )
            defaults = template.model_dump(include=profile_fields)
            updates = {
                field: value for field, value in defaults.items()
                if value and (not getattr(sample, field) and field not in sample.model_fields_set)
            }
            # The first demonstration catalog had no profile fields at all.
            if sample.description == starter_description and not sample.focus_areas:
                updates.update(focus_areas=defaults["focus_areas"],
                               patient_groups=defaults["patient_groups"],
                               qualifications=defaults["qualifications"],
                               work_history=defaults["work_history"],
                               description=template.description)
            if updates:
                catalog.sample_doctors[index] = SampleDoctor.model_validate(sample.model_dump() | updates)
                added["sample_doctors"] += 1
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
