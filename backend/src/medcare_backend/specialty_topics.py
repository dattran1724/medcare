"""Vietnamese patient-facing material for the starter catalog."""

from medcare_backend.clinic_api import SpecialtyTopic

GENERAL = "https://tamanhhospital.vn/chuyen-khoa/noi-tong-hop/"
HEART = "https://tamanhhospital.vn/dich-vu-y-te/dieu-tri-benh-tim-mach-nguoi-lon/"
LUNG = "https://tamanhhospital.vn/chuyen-khoa/noi-ho-hap/"
BONES = "https://tamanhhospital.vn/chuyen-khoa/noi-co-xuong-khop/"
CHILD = "https://tamanhhospital.vn/chuyen-khoa/nhi/"
SKIN = "https://tamanhhospital.vn/chuyen-khoa/da-lieu/"
PREPARATION = "https://bvdaihoc.com.vn/thu-vien-suc-khoe/di-kham-tai-benh-vien-dai-hoc-y-duoc-tp-ho-chi-minh-nguoi-benh-can-chuan-bi-gi-p-3874"
CHILD_PREPARATION = "https://tamanhhospital.vn/dich-vu-y-te/goi-kham-suc-khoe-hoc-duong/"


def topic(id, title, summary, question, items, source, *, assessment):
    return SpecialtyTopic(id=id, title=title, summary=summary, questions=[question],
                          preparation=items, source_url=source, assessment=assessment)


TOPICS = {
    "general": [
        topic("kham-ban-dau", "Khám ban đầu", "Dành cho người lớn muốn trao đổi về những thay đổi sức khỏe mới ghi nhận.",
              "Thông tin nào về thời điểm và diễn tiến triệu chứng sẽ giúp bác sĩ đánh giá?",
              ["Ghi vấn đề muốn trao đổi trước tiên.", "Ghi thời điểm bắt đầu và ảnh hưởng đến sinh hoạt."], GENERAL, assessment=[
                  "Lý do đi khám, triệu chứng bắt đầu khi nào, thay đổi ra sao và ảnh hưởng thế nào đến sinh hoạt.",
                  "Bệnh đã biết, thuốc đang dùng và các kết quả liên quan để cân nhắc khám, theo dõi hoặc giới thiệu chuyên khoa.",
              ]),
        topic("benh-man-tinh", "Theo dõi bệnh mạn tính", "Tái khám để xem lại diễn tiến và kế hoạch theo dõi.",
              "Lần tới tôi nên theo dõi thông tin nào tại nhà?",
              ["Mang kết quả khám hoặc xét nghiệm gần nhất nếu có.", "Ghi những thay đổi từ lần khám trước."], GENERAL, assessment=[
                  "Triệu chứng và chỉ số đã theo dõi thay đổi thế nào kể từ lần khám trước.",
                  "Khó khăn khi dùng thuốc, tác dụng không mong muốn và những việc cần theo dõi đến lần tái khám.",
              ]),
        topic("thuoc-ho-so", "Rà soát thuốc và hồ sơ", "Chuẩn bị khi đang dùng nhiều thuốc hoặc từng khám ở nhiều nơi.",
              "Đơn thuốc, thực phẩm bổ sung và kết quả cũ nào cần đối chiếu?",
              ["Ghi tên, liều và tần suất dùng từng thuốc.", "Mang đơn thuốc và ghi lại dị ứng đã biết."], PREPARATION, assessment=[
                  "Đối chiếu thuốc kê đơn, thuốc tự mua và thực phẩm bổ sung với thông tin trên đơn hoặc vỏ hộp.",
                  "Những thuốc có thể trùng, phản ứng từng gặp hoặc hướng dẫn dùng thuốc cần làm rõ.",
              ]),
    ],
    "cardiology": [
        topic("huyet-ap", "Huyết áp", "Trao đổi về các số đo huyết áp hoặc chuẩn bị tái khám.",
              "Tôi nên ghi các số đo như thế nào để dễ theo dõi giữa hai lần khám?",
              ["Mang bảng ghi huyết áp nếu đã theo dõi tại nhà.", "Mang danh sách thuốc hiện tại."], HEART, assessment=[
                  "So sánh các số đo huyết áp tại nhà với số đo khi thăm khám, có xét đến cách và thời điểm đo.",
                  "Xem tiền sử, các yếu tố nguy cơ tim mạch và khó khăn khi dùng thuốc huyết áp nếu đang điều trị.",
              ]),
        topic("nhip-tim", "Nhịp tim", "Chuẩn bị thông tin khi cần đánh giá nhịp tim hoặc tái khám rối loạn nhịp.",
              "Tôi nên mô tả lúc nhịp tim thay đổi ra sao?",
              ["Ghi lại thời điểm và thời gian kéo dài của những lần đã ghi nhận.",
               "Mang điện tâm đồ và kết quả khám liên quan nếu có."], HEART, assessment=[
                  "Mô tả cảm giác hồi hộp hoặc tim đập bất thường, thời điểm xuất hiện và mối liên hệ với sinh hoạt.",
                  "Đối chiếu mạch, thuốc đang dùng và điện tâm đồ đã có để cân nhắc bước đánh giá tiếp theo.",
              ]),
        topic("tai-kham-tim-mach", "Tái khám bệnh tim mạch", "Dành cho người đã được theo dõi bệnh mạch vành, van tim hoặc suy tim.",
              "Kết quả nào từ lần khám trước cần đối chiếu ở lần này?",
              ["Mang kết luận, đơn thuốc hoặc giấy ra viện đã có.", "Ghi thay đổi từ lần tái khám gần nhất."], HEART, assessment=[
                  "So sánh triệu chứng, khả năng vận động và kết quả đã có với lần khám trước.",
                  "Xem lại thuốc đang dùng, vấn đề gặp phải khi điều trị và kế hoạch theo dõi đã được hướng dẫn.",
              ]),
    ],
    "respiratory": [
        topic("ho-keo-dai", "Ho kéo dài ở người lớn", "Sắp xếp thông tin về cơn ho để trao đổi khi thăm khám hô hấp.",
              "Tôi nên ghi các thời điểm ho và ảnh hưởng đến giấc ngủ ra sao?",
              ["Ghi ho bắt đầu khi nào, thường xảy ra lúc nào.", "Mang kết quả khám hoặc phim chụp đã có."], LUNG, assessment=[
                  "Tìm hiểu ho khan hay có đờm, thời điểm thường ho và triệu chứng xuất hiện cùng cơn ho.",
                  "Hỏi về khói thuốc, môi trường làm việc, bệnh đường hô hấp và thuốc đang dùng.",
              ]),
        topic("hen-benh-phoi-man", "Hen và bệnh phổi mạn tính", "Chuẩn bị cho buổi tái khám bệnh đường thở đã được ghi nhận.",
              "Tôi có thể nhờ bác sĩ xem lại cách sử dụng thuốc hít không?",
              ["Mang thuốc hít đang dùng.", "Ghi những lúc triệu chứng ảnh hưởng đến sinh hoạt."], LUNG, assessment=[
                  "Xem mức ảnh hưởng của triệu chứng đến vận động, giấc ngủ và số đợt bệnh nặng lên từ lần khám trước.",
                  "Kiểm tra cách dùng dụng cụ hít nếu đang sử dụng và xem lại kết quả hô hấp đã có.",
              ]),
        topic("ket-qua-ho-hap", "Xem lại kết quả hô hấp", "Trao đổi về kết quả thăm khám hoặc đo chức năng hô hấp đã có.",
              "Kết quả nào có thể so sánh với lần khám trước?",
              ["Mang phiếu kết quả, phim và đơn thuốc liên quan.", "Ghi các câu hỏi về kết quả chưa rõ."], LUNG, assessment=[
                  "Đối chiếu kết quả đo hô hấp hoặc chụp phổi trước đây với triệu chứng hiện tại.",
                  "Làm rõ các kết quả còn thắc mắc và trao đổi khi nào cần theo dõi thêm theo chỉ định.",
              ]),
    ],
    "bones": [
        topic("khop", "Đau và cứng khớp", "Chuẩn bị mô tả vị trí và thời điểm khớp đau hoặc cứng.",
              "Tôi nên mô tả động tác nào khó thực hiện nhất?",
              ["Ghi khớp bị ảnh hưởng và thời điểm đau.", "Mang phim, kết quả xét nghiệm hoặc đơn thuốc nếu có."], BONES, assessment=[
                  "Xác định khớp nào bị ảnh hưởng, có sưng hay cứng khớp không và cứng khớp thường kéo dài bao lâu.",
                  "Đánh giá giới hạn vận động và đối chiếu kết quả chụp hoặc xét nghiệm liên quan nếu đã có.",
              ]),
        topic("cot-song", "Đau lưng và cột sống", "Trao đổi về đau lưng, cổ hoặc hạn chế vận động.",
              "Tư thế hay công việc nào cần mô tả để bác sĩ hiểu tình trạng?",
              ["Ghi vị trí đau và ảnh hưởng đến sinh hoạt.", "Mang kết quả chụp liên quan nếu đã có."], BONES, assessment=[
                  "Hỏi vị trí đau, đau có lan không, tư thế hoặc hoạt động nào làm triệu chứng thay đổi.",
                  "Xem ảnh hưởng đến đi lại và công việc, đồng thời hỏi về tê hoặc yếu nếu người bệnh từng gặp.",
              ]),
        topic("suc-khoe-xuong", "Sức khỏe xương", "Dành cho người muốn trao đổi về loãng xương hoặc theo dõi sức khỏe xương.",
              "Khi nào cần xem lại kết quả đo mật độ xương đã có?",
              ["Mang phiếu đo mật độ xương nếu có.", "Ghi tiền sử gãy xương và thuốc đang dùng."], BONES, assessment=[
                  "Xem tiền sử gãy xương, té ngã, thuốc đang dùng và các yếu tố ảnh hưởng đến sức khỏe xương.",
                  "Đối chiếu kết quả đo mật độ xương nếu đã làm và trao đổi kế hoạch theo dõi phù hợp.",
              ]),
    ],
    "pediatrics": [
        topic("ho-hap-tre-em", "Hô hấp ở trẻ", "Dành cho cha mẹ muốn trao đổi về ho hoặc triệu chứng đường thở của trẻ.",
              "Tôi nên ghi những thay đổi về ăn, ngủ và sinh hoạt của trẻ như thế nào?",
              ["Ghi thời điểm bắt đầu ho và các thay đổi đã quan sát.", "Mang đơn thuốc của trẻ nếu đã khám."], CHILD, assessment=[
                  "Hỏi thời điểm ho hoặc khò khè, số lần tái diễn và ảnh hưởng đến ăn, ngủ, vui chơi.",
                  "Xem tiền sử hô hấp, thuốc trẻ đã dùng và trao đổi các quan sát của người chăm sóc.",
              ]),
        topic("tieu-hoa-tre-em", "Tiêu hóa ở trẻ", "Chuẩn bị thông tin về những thay đổi tiêu hóa mà gia đình quan sát được.",
              "Thông tin nào về bữa ăn và triệu chứng sẽ giúp buổi khám đầy đủ hơn?",
              ["Ghi thời điểm và tần suất triệu chứng.", "Ghi những thay đổi trong bữa ăn hoặc sinh hoạt."], CHILD, assessment=[
                  "Hỏi về ăn uống, đau bụng, nôn hoặc thay đổi khi đi ngoài nếu có, kèm thời điểm và tần suất.",
                  "Xem lượng ăn uống, thay đổi cân nặng và các lần khám trước nếu liên quan.",
              ]),
        topic("tang-truong-dinh-duong", "Tăng trưởng và dinh dưỡng", "Dành cho cha mẹ muốn trao đổi về cân nặng, chiều cao hoặc thói quen ăn uống.",
              "Sau buổi khám tôi nên theo dõi những chỉ số nào?",
              ["Mang sổ sức khỏe hoặc số đo chiều cao, cân nặng đã ghi.", "Ghi chú bữa ăn và thay đổi gần đây."], CHILD_PREPARATION, assessment=[
                  "Xem diễn tiến cân nặng và chiều dài hoặc chiều cao theo tuổi qua các lần đo đã ghi.",
                  "Trao đổi khẩu phần, thói quen ăn và những khó khăn khi ăn mà gia đình quan sát được.",
              ]),
    ],
    "dermatology": [
        topic("mun", "Mụn", "Trao đổi về diễn tiến mụn và các sản phẩm đã sử dụng.",
              "Tôi nên mang thông tin gì về các thuốc hoặc sản phẩm đã thử?",
              ["Ghi tên kem bôi, thuốc và sản phẩm đang dùng.", "Ghi kết quả hoặc phản ứng đã quan sát."], SKIN, assessment=[
                  "Xem vị trí, dạng tổn thương và tình trạng thâm hoặc sẹo nếu đã xuất hiện.",
                  "Hỏi quá trình dùng thuốc hoặc sản phẩm chăm sóc da và phản ứng đã gặp.",
              ]),
        topic("ngua-phat-ban", "Ngứa và phát ban", "Chuẩn bị mô tả những thay đổi trên da theo từng đợt.",
              "Tôi nên mô tả sự thay đổi của vùng da theo thời gian như thế nào?",
              ["Ghi vị trí, thời điểm và yếu tố đi kèm nếu nhận thấy.", "Mang ảnh đã chụp nếu vùng da đã thay đổi."], SKIN, assessment=[
                  "Xem vị trí, hình dạng và thời gian tồn tại của tổn thương. Đối chiếu ảnh nếu tổn thương thay đổi.",
                  "Hỏi về sản phẩm tiếp xúc, thuốc dùng gần đây và các đợt tương tự từng xảy ra.",
              ]),
        topic("toc-mong", "Thay đổi ở tóc và móng", "Dành cho người muốn trao đổi về những thay đổi ở tóc, da đầu hoặc móng.",
              "Thay đổi nào tôi nên ghi lại để dễ so sánh khi tái khám?",
              ["Ghi thời điểm nhận thấy thay đổi.", "Mang thông tin về các sản phẩm hoặc thuốc đã sử dụng."], SKIN, assessment=[
                  "Xem thay đổi ở tóc, da đầu hoặc móng theo vị trí, thời gian và mức độ lan rộng.",
                  "Hỏi về thói quen chăm sóc, hóa chất hoặc thuốc đã dùng để chọn bước đánh giá phù hợp.",
              ]),
    ],
}
