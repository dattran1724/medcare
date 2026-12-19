"""Vietnamese health education articles for the starter clinic catalog."""

from medcare_backend.clinic_api import Article


def guide(id, title, category, excerpt, source_url, body):
    return Article(id=id, title=title, category=category, excerpt=excerpt,
                   source_url=source_url, paragraphs=body.strip().split("\n\n"))


HEALTH_GUIDES = [
    guide(
        "chuan-bi-buoi-kham", "Chuẩn bị gì trước buổi khám?", "Đi khám",
        "Chuẩn bị một trang ghi chú về triệu chứng, thuốc đang dùng và điều cần hỏi để tận dụng tốt thời gian gặp bác sĩ.",
        "https://bvdaihoc.com.vn/thu-vien-suc-khoe/di-kham-tai-benh-vien-dai-hoc-y-duoc-tp-ho-chi-minh-nguoi-benh-can-chuan-bi-gi-p-3874",
        """
Trước một buổi khám, bạn có thể ghi thông tin vào điện thoại hoặc một tờ giấy. Mục tiêu là giúp bác sĩ hiểu vì sao bạn đến khám, vấn đề thay đổi thế nào và những việc đã làm trước đó. Khi có nhiều mối quan tâm, chọn điều ảnh hưởng nhất đến sinh hoạt để trao đổi ngay từ đầu.

## Ghi lại diễn tiến bằng lời của bạn

Ghi triệu chứng bắt đầu khi nào, xảy ra liên tục hay từng đợt, một đợt kéo dài bao lâu và thường xuất hiện lúc nào. Nêu điều bạn thực sự quan sát được, chẳng hạn cơn đau xuất hiện khi đi bộ hoặc khó chịu làm bạn thức giấc. Nếu chưa nhớ ngày cụ thể, ghi khoảng thời gian ước tính.

## Đem theo thông tin về thuốc và hồ sơ liên quan

Liệt kê thuốc kê đơn, thuốc mua ngoài, vitamin và thực phẩm bổ sung đang dùng. Nếu khó nhớ tên hoặc hàm lượng, mang vỏ hộp hoặc chụp ảnh nhãn để bác sĩ đối chiếu. Ghi thuốc từng gây dị ứng hoặc phản ứng bất thường, kèm biểu hiện bạn nhớ được.

Chọn kết quả xét nghiệm, phim chụp, đơn thuốc và giấy ra viện liên quan đến mục đích khám. Xếp theo ngày để tiện so sánh. Kiểm tra với nơi tiếp nhận xem lần khám của bạn cần giấy tờ nào hoặc có yêu cầu chuẩn bị riêng cho xét nghiệm hay thủ thuật đã hẹn.

## Trước khi rời phòng khám

Hỏi rõ bước tiếp theo, thời điểm nhận kết quả, khi nào cần tái khám và liên hệ ở đâu nếu chưa hiểu hướng dẫn. Nếu có thay đổi về thuốc, ghi lại tên thuốc, cách dùng và thời gian sử dụng theo hướng dẫn đã nhận. Bạn có thể nhắc lại bằng lời của mình để bác sĩ xác nhận những điểm quan trọng.
"""),
    guide(
        "bua-an-da-dang", "Xây dựng bữa ăn đa dạng mỗi ngày", "Dinh dưỡng",
        "Cách thay đổi bữa ăn quen thuộc để có thêm rau, trái cây và nguồn đạm đa dạng, đồng thời giảm lượng muối và đường.",
        "https://www.who.int/vietnam/news/fact-sheets/detail/healthy-diet",
        """
Ăn đa dạng bắt đầu từ những món quen thuộc. Thay vì đổi toàn bộ thực đơn cùng lúc, hãy nhìn lại vài bữa gần nhất và chọn một việc có thể duy trì, chẳng hạn thêm một món rau vào bữa tối hoặc uống nước lọc thay nước ngọt vào ngày làm việc.

## Phối hợp các nhóm thực phẩm trong tuần

Một bữa ăn có thể gồm cơm hoặc một loại thực phẩm giàu tinh bột, món rau và một nguồn đạm như cá, trứng, thịt nạc, đậu hoặc đậu phụ. Đổi loại rau và nguồn đạm qua các bữa để có nhiều loại chất dinh dưỡng hơn. Chẳng hạn, hôm nay ăn cơm với cá và rau luộc, hôm sau đổi sang đậu phụ và một loại rau khác.

Ưu tiên trái cây nguyên miếng thay cho nước ép trong sinh hoạt thường ngày. Khi thuận tiện, chọn ngũ cốc nguyên hạt hoặc thêm các loại đậu vào bữa ăn. Rau đông lạnh hoặc đóng hộp vẫn có thể là lựa chọn hữu ích nếu sản phẩm ít muối và không thêm đường.

## Nhận ra muối và đường trong những món thường dùng

Nước chấm, mì ăn liền, đồ muối chua, thịt chế biến sẵn và gia vị đóng gói đều có thể đóng góp natri. Khi mua hai sản phẩm cùng loại, so sánh lượng natri trên cùng cơ sở ghi ở nhãn, chẳng hạn trên 100 g. Khi nấu, thử nêm ít hơn một chút và dùng hành, gừng, chanh hoặc các loại rau thơm để tạo vị.

Đồ uống ngọt là một nơi dễ bắt đầu giảm đường. Đặt nước lọc ngay bàn ăn, giảm dần lượng đường khi pha đồ uống hoặc chọn loại không thêm đường nếu phù hợp với khẩu vị.

## Áp dụng theo nhu cầu của từng người

Khẩu phần phụ thuộc vào tuổi, mức vận động và tình trạng sức khỏe. Nếu đã được hướng dẫn một chế độ ăn điều trị hoặc đang cần điều chỉnh dinh dưỡng cho trẻ, hãy hỏi người đang theo dõi để biết thay đổi nào phù hợp.
"""),
    guide(
        "van-dong-hang-ngay", "Thêm vận động vào ngày bận rộn", "Vận động",
        "Xây lịch vận động từ những khoảng thời gian ngắn và nhận biết cường độ vừa để theo dõi tiến độ của chính mình.",
        "https://www.who.int/health-topics/noncommunicable-diseases/physical-activity",
        """
Vận động bao gồm đi bộ, đi xe đạp, tập thể dục và nhiều hoạt động trong công việc hoặc sinh hoạt. Nếu một ngày khó dành ra một khoảng dài, bạn có thể chia thành các đoạn ngắn. Điều hữu ích là chọn việc có thể lặp lại và tăng dần theo khả năng.

## Hiểu mục tiêu và cường độ vận động

WHO khuyến nghị người trưởng thành thực hiện ít nhất 150 phút vận động aerobic cường độ vừa mỗi tuần, hoặc lượng vận động mạnh tương đương, và tập tăng sức mạnh các nhóm cơ lớn ít nhất hai ngày mỗi tuần. Người mới bắt đầu có thể tích lũy từng phần và tăng dần, không cần đạt mục tiêu ngay tuần đầu.

Đi bộ nhanh là một ví dụ về vận động vừa với nhiều người. Một cách tự quan sát thường dùng là bạn thở nhanh hơn nhưng vẫn có thể nói chuyện khi đang vận động. Mức phù hợp có thể thay đổi theo thể lực, tốc độ, địa hình và tình trạng sức khỏe.

## Biến việc vận động thành một phần của lịch ngày

Chọn một thời điểm dễ nhớ như sau bữa trưa, khi đến bến xe hoặc trước khi tắm buổi tối. Một kế hoạch ban đầu có thể là đi bộ 10 phút vào ba ngày trong tuần. Đánh dấu các buổi đã làm rồi tăng thời gian hoặc số buổi khi thấy lịch hiện tại phù hợp.

Nếu phải ngồi lâu, tận dụng lúc kết thúc một cuộc họp hoặc sau một chặng học để đứng dậy và đi lại. Nếu trời mưa hoặc không tiện ra ngoài, cân nhắc đi bộ trong nhà hoặc một hoạt động quen thuộc có thể thực hiện an toàn.

## Điều chỉnh theo thể trạng

Chọn hoạt động phù hợp với khả năng vận động và điều kiện nơi tập. Nếu đang hồi phục sau bệnh, có hạn chế vận động hoặc đã được dặn giới hạn gắng sức, hỏi người theo dõi trước khi tăng cường độ. Ghi lại thời gian vận động và cảm nhận sau buổi tập để điều chỉnh dần.
"""),
    guide(
        "rua-tay-dung-luc", "Rửa tay đúng lúc, đúng cách", "Phòng bệnh",
        "Nhận biết lúc cần rửa tay, thực hành đủ các vùng dễ bỏ sót và tạo thói quen tại nhà, trường học hoặc nơi làm việc.",
        "https://www.unicef.org/vietnam/vi/nh%E1%BB%AFng-c%C3%A2u-chuy%E1%BB%87n/t%E1%BA%A5t-c%E1%BA%A3-nh%E1%BB%AFng-%C4%91i%E1%BB%81u-b%E1%BA%A1n-c%E1%BA%A7n-bi%E1%BA%BFt-v%E1%BB%81-r%E1%BB%ADa-tay",
        """
Một bàn tay trông sạch vẫn có thể mang mầm bệnh. Rửa tay với xà phòng và nước sạch giúp loại bỏ chất bẩn và giảm nguy cơ đưa mầm bệnh vào mắt, mũi, miệng hoặc truyền sang thức ăn. Hiệu quả phụ thuộc vào việc thực hiện đúng lúc và chà đủ các vùng trên bàn tay.

## Những thời điểm dễ bỏ sót

Rửa tay trước khi chế biến thức ăn hoặc ăn uống, sau khi sử dụng nhà vệ sinh, sau khi ho, hắt hơi hoặc xì mũi và sau khi thay tã cho trẻ. Sau khi xử lý rác hoặc tiếp xúc với động vật, rửa tay trước khi quay lại các việc như chuẩn bị bữa ăn. Nếu đang nấu, nhớ rửa tay sau khi chạm thực phẩm sống rồi mới chuyển sang món đã nấu chín.

## Thực hiện đủ các vùng trên bàn tay

Làm ướt tay, dùng xà phòng và chà lòng bàn tay, mu tay, giữa các ngón, quanh ngón cái và đầu ngón tay. Chà ít nhất 20 giây, sau đó xả kỹ dưới nước sạch và lau khô bằng khăn sạch. Những vùng quanh móng và giữa các ngón nên được chú ý vì dễ bị rửa qua loa.

Khi tay dính đất, dầu mỡ hoặc chất bẩn nhìn thấy được, dùng xà phòng và nước để làm sạch. Trong tình huống không có sẵn chỗ rửa, dung dịch sát khuẩn tay phù hợp có thể dùng tạm theo hướng dẫn sản phẩm. Luôn để sản phẩm xa tầm tay trẻ nhỏ và giám sát khi trẻ sử dụng.

## Tạo thói quen cho cả gia đình

Đặt xà phòng ở nơi dễ với tới, dùng lời nhắc ngắn gắn với công việc như “rửa tay trước khi ăn”, và làm mẫu để trẻ biết chà cả ngón cái lẫn đầu ngón. Nếu hay quên khi nấu, hãy chuẩn bị trước dụng cụ cho đồ sống và đồ chín để việc chuyển bước trở thành lời nhắc rửa tay.
"""),
    guide(
        "do-huyet-ap-tai-nha", "Đo huyết áp tại nhà và ghi lại kết quả", "Đi khám",
        "Cách chuẩn bị trước khi đo, chọn tư thế đúng và ghi nhật ký để bác sĩ có thể đối chiếu qua nhiều ngày.",
        "https://bvdaihoc.com.vn/thu-vien-suc-khoe/so-tay-toan-dien-ve-thuoc-tang-huyet-ap-nhung-dieu-can-biet-p-3590",
        """
Một số đo huyết áp có thể thay đổi theo hoạt động vừa thực hiện, tư thế và thời điểm đo. Khi bác sĩ đề nghị theo dõi tại nhà, hãy cố gắng đo trong điều kiện nhất quán để những số đo ở các ngày khác nhau dễ so sánh hơn. Bạn có thể mang máy đến lần khám để được hướng dẫn cách dùng.

## Chuẩn bị máy và chỗ ngồi

Ưu tiên máy đo bắp tay có vòng bít phù hợp với chu vi cánh tay. Chọn ghế có tựa lưng và một mặt bàn đủ cao để đỡ tay. Trước khi đo, tránh hút thuốc, dùng đồ uống chứa caffeine hoặc tập luyện trong khoảng 30 phút. Ngồi nghỉ yên ít nhất 5 phút ở nơi thuận tiện, hạn chế trò chuyện hay dùng điện thoại trong lúc đo.

## Đặt tay đúng và ghi chỉ số đầy đủ

Ngồi tựa lưng, đặt hai bàn chân trên sàn và không bắt chéo chân. Quấn vòng bít trên phần bắp tay trần theo chỉ dẫn của máy, đỡ tay để cánh tay ở ngang mức tim. Ngồi yên và không nói trong khi máy đang đo. Theo kế hoạch được hướng dẫn, có thể đo hai lần cách nhau ít nhất một phút và ghi lại cả hai kết quả.

Ghi ngày, giờ, số đo tâm thu và tâm trương, và nhịp tim nếu máy hiển thị. Bạn có thể chú thích thêm hoàn cảnh khác thường, chẳng hạn vừa vận động trước khi ngồi nghỉ, khó ngủ hoặc bỏ lỡ một liều thuốc. Các ghi chú đó giúp bác sĩ hiểu bối cảnh khi xem lại.

## Dùng nhật ký để trao đổi khi tái khám

Mang nhật ký và đơn thuốc đang dùng. Hỏi bác sĩ nên đo vào thời điểm nào, duy trì theo dõi bao lâu và cần liên hệ khi kết quả khác thường ra sao. Tiếp tục dùng thuốc theo đơn đã được hướng dẫn và trao đổi với người kê đơn trước khi thay đổi, kể cả khi một lần đo cao hoặc thấp hơn thường lệ.
"""),
    guide(
        "su-dung-khang-sinh-co-trach-nhiem", "Dùng kháng sinh đúng chỉ định", "Phòng bệnh",
        "Hiểu vì sao không nên tự mua hoặc dùng lại kháng sinh, và các câu hỏi nên làm rõ khi được cấp đơn.",
        "https://www.who.int/vietnam/vi/news/detail/20-11-2023-everyone-has-a-responsibility-to-prevent-antimicrobial-resistance-in-viet-nam",
        """
Kháng sinh được dùng để điều trị một số nhiễm khuẩn do vi khuẩn. Cảm lạnh thông thường do virus và kháng sinh không điều trị được virus gây cảm lạnh. Quyết định có cần kháng sinh hay không phụ thuộc vào đánh giá chuyên môn trong từng lần mắc bệnh, kể cả khi triệu chứng trông giống đợt trước.

## Vì sao không tự mua hoặc dùng lại đơn cũ?

Thuốc phù hợp với một người hoặc một lần bệnh có thể không phù hợp ở lần khác. Việc dùng thuốc khi không cần thiết làm tăng nguy cơ tác dụng không mong muốn và góp phần vào tình trạng vi khuẩn kháng thuốc. Khi đó, các nhiễm khuẩn do vi khuẩn kháng thuốc có thể trở nên khó điều trị hơn.

Không chia sẻ kháng sinh cho người khác và không lấy phần thuốc còn dư để tự điều trị. Nếu giữ thuốc cũ ở nhà, kiểm tra với dược sĩ về cách xử lý phù hợp thay vì để lẫn với thuốc đang dùng.

## Làm rõ hướng dẫn trước khi bắt đầu

Khi được kê đơn, bạn nên hỏi tên thuốc, lý do dùng, thời gian sử dụng và cách xử lý nếu quên liều. Báo cho người kê đơn về những phản ứng thuốc bạn từng gặp, thuốc khác đang dùng và tình trạng sức khỏe có liên quan. Giữ đơn hoặc ảnh đơn để dễ kiểm tra lại hướng dẫn.

Dùng thuốc theo đơn hiện tại. Nếu thấy đỡ, triệu chứng chưa cải thiện hoặc gặp phản ứng bất thường, hãy trao đổi với người kê đơn về bước tiếp theo. Thời gian điều trị do người có chuyên môn xác định tùy bệnh và thuốc, nên tự rút ngắn hoặc kéo dài đơn đều có thể gây vấn đề.

## Một tình huống thường gặp

Nếu một người thân có triệu chứng giống bạn và hỏi xin thuốc, hãy khuyến khích họ trao đổi với nhân viên y tế thay vì dùng chung đơn. Mỗi người có bệnh sử, dị ứng và thuốc đang dùng khác nhau, nên cùng một biểu hiện không đủ để chọn thuốc cho cả hai.
"""),
    guide(
        'chuan-bi-tai-kham', 'Đi tái khám nên mang theo những gì?', 'Đi khám',
        'Cách sắp xếp hồ sơ, ghi thay đổi từ lần khám trước và thống nhất kế hoạch theo dõi.',
        'https://bvdaihoc.com.vn/thu-vien-suc-khoe/di-kham-tai-benh-vien-dai-hoc-y-duoc-tp-ho-chi-minh-nguoi-benh-can-chuan-bi-gi-p-3874',
        """
Buổi tái khám giúp bác sĩ so sánh tình trạng hiện tại với lần đánh giá trước. Một bản ghi ngắn theo thứ tự thời gian thường giúp cuộc trao đổi dễ theo dõi hơn khi có nhiều kết quả hoặc nhiều người cùng tham gia chăm sóc.

## Gom giấy tờ theo lần điều trị

Chuẩn bị giấy hẹn, đơn thuốc gần nhất, kết quả xét nghiệm hoặc phim chụp liên quan. Nếu đã khám thêm ở nơi khác, mang kết luận hoặc đơn mới để bác sĩ biết điều gì đã thay đổi. Với hồ sơ điện tử, mở sẵn phiếu cần xem và kiểm tra ngày thực hiện, tên người bệnh trước khi đến.

## Ghi thay đổi có thể đối chiếu

Chọn vài ghi nhận cụ thể: triệu chứng giảm hay tăng, hoạt động nào làm dễ chịu hoặc khó chịu hơn, số lần quên thuốc và phản ứng từng gặp. Nếu được dặn theo dõi chỉ số tại nhà, mang bản ghi có ngày giờ. Đừng suy đoán nguyên nhân thay cho những gì bạn trực tiếp quan sát.

## Xác nhận các việc sau buổi khám

Hỏi khi nào cần làm xét nghiệm tiếp, ở đâu nhận kết quả và lần sau phải mang gì. Nếu đổi đơn, ghi rõ thuốc nào tiếp tục và thuốc nào thay đổi theo lời dặn. Đặt nhắc lịch ngay khi biết ngày hẹn hoặc ghi lại thời điểm phải chủ động liên hệ.
"""),
    guide(
        'lap-danh-sach-thuoc', 'Lập danh sách thuốc để mang đi khám', 'Đi khám',
        'Ghi thuốc theo cách giúp bác sĩ đối chiếu những gì bạn đang dùng thực tế.',
        'https://bvdaihoc.com.vn/thu-vien-suc-khoe/di-kham-tai-benh-vien-dai-hoc-y-duoc-tp-ho-chi-minh-nguoi-benh-can-chuan-bi-gi-p-3874',
        """
Danh sách thuốc giúp bác sĩ đối chiếu giữa các đơn và nhận biết những thay đổi xảy ra từ lần khám trước. Điều cần ghi là cách bạn dùng thực tế. Có thể làm trên điện thoại hoặc giấy, miễn là cập nhật được sau mỗi lần đổi đơn.

## Ghi theo từng sản phẩm

Ghi tên trên nhãn, hàm lượng nếu đọc được, liều bạn dùng, thời điểm dùng và mục đích nếu đã được giải thích. Kể cả những sản phẩm chỉ dùng khi cần, thuốc mua ngoài, vitamin và thực phẩm bổ sung. Khi không chắc tên, chụp rõ mặt hộp và nhãn thay vì đoán.

## Ghi phản ứng và khó khăn riêng

Để một mục riêng cho dị ứng và phản ứng bạn từng gặp. Nếu có thể, ghi biểu hiện và thời điểm so với lúc dùng thuốc. Ghi cả những liều hay bỏ quên hoặc lý do không dùng đều, chẳng hạn lịch làm việc hoặc khó lấy thuốc. Các chi tiết này giúp cuộc trao đổi tập trung vào tình huống thực tế.

## Kiểm tra lại trước khi về

Nếu bác sĩ sửa đơn, hỏi rõ thuốc cũ nào còn dùng, thuốc mới bắt đầu khi nào và liên hệ ở đâu nếu có vướng mắc. Cập nhật danh sách sau buổi khám và ghi ngày thay đổi để những lần khám kế tiếp có thể đối chiếu.
"""),
    guide(
        'doc-phieu-xet-nghiem', 'Đọc các mục cơ bản trên phiếu xét nghiệm', 'Đi khám',
        'Phân biệt kết quả, đơn vị và khoảng tham chiếu để chuẩn bị câu hỏi cho lần khám.',
        'https://www.medlineplus.gov/lab-tests/how-to-understand-your-lab-results/',
        """
Khi nhận phiếu xét nghiệm, hãy xem đúng người bệnh, ngày lấy mẫu và tên xét nghiệm trước. Một dấu cao hoặc thấp trên phiếu giúp nhận diện kết quả cần hỏi thêm, nhưng ý nghĩa còn phụ thuộc vào triệu chứng, thuốc đang dùng và lý do bác sĩ chỉ định.

## Đọc đủ ba thông tin trên một dòng

Đọc tên chỉ số, kết quả kèm đơn vị và khoảng tham chiếu trên chính phiếu đó. Khoảng tham chiếu có thể khác theo phòng xét nghiệm, cách đo hoặc nhóm tuổi. Khi so với kết quả cũ, kiểm tra hai phiếu có cùng xét nghiệm và đơn vị hay không. Nếu thấy khác, mang cả hai phiếu để bác sĩ đối chiếu.

## Hỏi về điều kiện lấy mẫu

Một số xét nghiệm chịu ảnh hưởng của thời điểm lấy mẫu, việc ăn uống, vận động hoặc thuốc. Ghi lại những điều liên quan nếu được hỏi. Nếu có chữ “dương tính”, “âm tính” hoặc “không xác định”, hỏi kết quả đang nói về điều gì và có cần làm thêm bước nào không.

## Chuẩn bị câu hỏi trước khi tái khám

Đánh dấu chỉ số muốn hiểu, hỏi vì sao xét nghiệm được chỉ định, kết quả thay đổi gì so với lần trước và khi nào cần theo dõi lại. Trao đổi trước khi tự điều chỉnh thuốc hoặc chế độ điều trị chỉ dựa trên phiếu.
"""),
    guide(
        'doc-nhan-dinh-duong', 'Đọc nhãn dinh dưỡng khi chọn thực phẩm đóng gói', 'Dinh dưỡng',
        'So sánh theo cùng khẩu phần và nhận biết lượng natri hoặc đường trong phần bạn ăn.',
        'https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label',
        """
Khi cầm hai gói thực phẩm tương tự, hãy xem bảng dinh dưỡng ở mặt sau. Bạn có thể tập trung vào một chỉ số phù hợp mục tiêu, chẳng hạn natri khi muốn giảm ăn mặn, thay vì cố đọc và ghi nhớ toàn bộ thông tin cùng lúc.

## Kiểm tra bảng tính theo bao nhiêu

Con số có thể tính cho một khẩu phần, mỗi 100 g, mỗi 100 ml hoặc cả bao bì. Nếu bảng ghi cho một khẩu phần mà bạn ăn hai phần, lượng chất dinh dưỡng thực tế sẽ gấp đôi con số ghi cho một phần. Một chai nhỏ cũng có thể có nhiều hơn một khẩu phần trên nhãn.

## So hai sản phẩm trên cùng cơ sở

Khi so sánh, dùng cùng một lượng, chẳng hạn natri trên 100 g hoặc giá trị của một khẩu phần cùng kích cỡ. Tìm mục natri hoặc muối nếu đang giảm ăn mặn. Với đồ uống, xem lượng đường và kích thước chai để ước tính phần bạn thường uống.

## Đọc cùng với danh sách thành phần

Bảng dinh dưỡng cho biết số lượng, còn danh sách thành phần mô tả sản phẩm gồm những gì. Nếu muốn so sánh lượng đường thêm vào, dùng dòng “đường bổ sung” khi nhãn có công bố. Bắt đầu với một nhóm mua thường xuyên như nước uống, bánh mì hoặc nước sốt để việc so sánh dễ duy trì.
"""),
    guide(
        'giam-muoi-trong-bep', 'Giảm muối từ những bữa ăn quen thuộc', 'Dinh dưỡng',
        'Tìm nguồn muối thường gặp và giảm dần lượng dùng khi nấu, chấm và chọn thực phẩm.',
        'https://www.who.int/vietnam/vi/news/detail/27-09-2014-world-heart-day-2014-salt-reduction-saves-lives',
        """
Vị mặn có thể đến từ muối hạt, nước mắm, nước tương, viên nêm hoặc đồ ăn đã chế biến. Để thay đổi từ từ, hãy nhìn lại bữa ăn hay lặp lại nhất trong tuần và chọn một nguồn có thể giảm đều đặn.

## Giảm phần gia vị thêm vào

Dùng thìa để ước lượng gia vị thay vì đổ trực tiếp từ chai. Nêm nhẹ trước rồi nếm lại sau khi món ăn đã hoàn thành. Tận dụng vị thơm của hành, gừng, tiêu, sả hoặc vị chua của chanh tùy món. Khi dùng nước chấm, lấy một lượng nhỏ ra đĩa riêng để dễ biết mình đã dùng bao nhiêu.

## Để ý đồ ăn có sẵn

Mì ăn liền, thực phẩm muối chua, thịt chế biến và một số loại sốt có thể chứa nhiều natri. Khi mua hai sản phẩm giống nhau, so sánh nhãn trên cùng một lượng. Với món đóng gói kèm gia vị riêng, cân nhắc dùng ít gói nêm hơn nếu phù hợp với cách chế biến.

## Theo dõi một thay đổi trong từng tuần

Chọn một việc có thể kiểm tra, như nêm ít nước mắm vào canh hoặc giảm tần suất dùng đồ muối chua. Khi cả nhà đã quen khẩu vị mới, chuyển sang thói quen khác. Nếu đã được hướng dẫn chế độ ăn điều trị, hỏi người theo dõi về mục tiêu dành riêng cho bạn.
"""),
    guide(
        'chon-do-uong-it-duong', 'Chọn đồ uống ít đường trong ngày', 'Dinh dưỡng',
        'Nhận diện đồ uống có đường và thay đổi từng bước trong những tình huống thường gặp.',
        'https://www.who.int/vietnam/news/fact-sheets/detail/healthy-diet',
        """
Đường trong đồ uống dễ bị bỏ sót vì nhiều người ghi nhớ món đã ăn hơn là những gì đã uống. Hãy chọn một ngày điển hình và ghi lại các lần dùng cà phê pha sẵn, trà sữa, nước ngọt hoặc nước trái cây để biết thay đổi nào thuận tiện nhất.

## Bắt đầu từ lần uống lặp lại nhiều nhất

Nếu thường mua đồ uống ngọt vào buổi trưa, thử chọn nước lọc hoặc trà không thêm đường vào một vài ngày trong tuần. Khi pha tại nhà, dùng thìa đong để biết mình đã cho bao nhiêu và giảm dần theo khẩu vị. Có thể đặt bình nước ở bàn làm việc để lựa chọn ít đường luôn sẵn.

## Kiểm tra lượng đường theo cả chai

Trên nhãn, xem con số là cho một khẩu phần hay cả chai. Khi gọi đồ uống, lưu ý ở một số món đường còn đến từ siro, sốt hoặc phần thêm. Nếu lựa chọn nước ép trái cây, WHO vẫn tính đường có trong nước ép vào nhóm đường tự do, nên có thể thay bằng trái cây nguyên quả trong những bữa thông thường.

## Duy trì thay đổi phù hợp

Đặt mục tiêu theo thói quen cụ thể, như đổi đồ uống trong bữa trưa ngày làm việc, rồi nhìn lại sau một tuần. Nếu có hướng dẫn riêng về dinh dưỡng, hãy điều chỉnh theo kế hoạch đã được tư vấn.
"""),
    guide(
        'giam-thoi-gian-ngoi-lau', 'Giảm ngồi lâu khi học và làm việc', 'Vận động',
        'Dùng các mốc chuyển công việc để chen vận động ngắn vào một ngày thường phải ngồi nhiều.',
        'https://www.who.int/europe/news-room/fact-sheets/item/physical-activity',
        """
Một ngày có buổi tập vẫn có thể gồm nhiều giờ ngồi liên tục. Khi lịch học hoặc làm việc khó thay đổi, hãy tìm các đoạn chuyển việc có sẵn để đứng lên, dịch chuyển hoặc đi bộ nhẹ theo khả năng.

## Tìm mốc dễ nhớ thay vì chờ có thời gian rảnh

Bạn có thể đi lấy nước sau khi xong một việc, đứng dậy khi kết thúc một cuộc họp hoặc đi một vòng khi chờ bắt đầu tiết học. Chọn các mốc vốn có trong lịch để không phải nhớ thêm một kế hoạch riêng. Khi họp qua điện thoại và không cần nhìn màn hình, cân nhắc đứng lên hoặc đi lại nếu điều kiện cho phép.

## Chọn một cách phù hợp với không gian

Nếu văn phòng nhỏ, thử đứng lên đổi tư thế hoặc đi vài bước trong lối đi an toàn. Tại nhà có thể dành một quãng ngắn đi lại giữa hai việc liên tiếp. Người có hạn chế vận động có thể chọn cách đổi tư thế hoặc hoạt động thích hợp với hướng dẫn của người theo dõi.

## Nhìn lại phần dễ duy trì

Đánh dấu các mốc đã áp dụng trong vài ngày và giữ lại những mốc phù hợp nhất. Các khoảng ngắn này có thể giảm thời gian ngồi liên tục và được kết hợp với đi bộ nhanh, tập sức mạnh hoặc hình thức vận động khác trong tuần.
"""),
    guide(
        'bat-dau-tap-suc-manh', 'Bắt đầu tập sức mạnh theo khả năng', 'Vận động',
        'Hiểu tập sức mạnh là gì và cách xây một lịch đơn giản cho người mới.',
        'https://www.who.int/europe/news-room/fact-sheets/item/physical-activity',
        """
Tập sức mạnh là các hoạt động khiến cơ làm việc với lực cản, chẳng hạn dùng trọng lượng cơ thể, dây đàn hồi hoặc tạ. WHO khuyến nghị người trưởng thành tập các nhóm cơ chính ít nhất hai ngày mỗi tuần, ở mức phù hợp với thể trạng.

## Bắt đầu từ mục tiêu đơn giản

Chọn một thời gian cố định và một số động tác bạn biết cách thực hiện. Có thể bắt đầu với động tác đứng lên từ ghế chắc chắn hoặc đẩy tường nếu phù hợp. Chọn chỗ bằng phẳng, giày dép phù hợp và dụng cụ còn nguyên vẹn. Nếu chưa từng tập, có thể nhờ người có chuyên môn hướng dẫn tư thế.

## Ưu tiên kiểm soát động tác

Thực hiện với tốc độ có thể kiểm soát và bắt đầu bằng mức phù hợp. Khi đã quen, tăng từng yếu tố một, chẳng hạn thêm một vài lần thực hiện hoặc đổi sang lực cản cao hơn một chút. Ghi lại bài đã tập và cảm nhận để dễ điều chỉnh ở lần sau.

## Ghép với lịch vận động trong tuần

Bạn có thể chọn hai ngày thuận tiện để cố định thói quen và kết hợp đi bộ hay hoạt động aerobic ở những ngày khác. Nếu đang hồi phục sau chấn thương hoặc có giới hạn gắng sức, hỏi người theo dõi trước khi tăng mức tập hoặc thay đổi loại bài.
"""),
    guide(
        'van-dong-tuoi-cao', 'Vận động và giữ thăng bằng ở tuổi cao', 'Vận động',
        'Chọn hoạt động phù hợp với khả năng đi lại, đồng thời bố trí không gian tập thuận tiện và an toàn.',
        'https://www.who.int/tools/your-life-your-health/life-phase/later-adulthood/being-active-in-later-adulthood',
        """
Ở tuổi cao, khả năng đi lại và giữ thăng bằng có thể thay đổi theo thời gian. Vận động đều đặn có thể hỗ trợ sức mạnh và khả năng thực hiện những việc thường ngày. Hãy bắt đầu từ hoạt động quen thuộc và có thể thực hiện trong điều kiện an toàn.

## Phối hợp các dạng hoạt động

Đi bộ hoặc các hoạt động nhịp nhàng giúp duy trì sức bền. Hoạt động tăng sức mạnh và thăng bằng cũng có vai trò quan trọng ở người lớn tuổi. WHO khuyến khích tập các hoạt động đa dạng có chú trọng thăng bằng và sức mạnh, điều chỉnh theo khả năng của từng người.

## Chọn nơi và người hỗ trợ khi cần

Khi đi bộ, chọn đường bằng, có đủ ánh sáng và có chỗ nghỉ nếu cần. Trong nhà, dọn vật cản và dùng điểm tựa chắc chắn ở những hoạt động cần giữ thăng bằng. Nếu từng bị ngã, đang choáng khi đứng lên hoặc chưa tự tin khi đi lại, hỏi người theo dõi về loại hoạt động phù hợp và tập cùng người hỗ trợ khi cần.

## Bắt đầu ở mức có thể duy trì

Chọn giờ trong ngày bạn thường thấy khoẻ và dự tính một phương án trong nhà khi thời tiết không thuận lợi. Ghi số buổi đã thực hiện và mức độ dễ chịu để điều chỉnh. Ưu tiên tính đều đặn và sự phù hợp với thể trạng.
"""),
    guide(
        'tach-thuc-pham-song-va-chin', 'Giữ bếp an toàn khi chế biến thực phẩm', 'Phòng bệnh',
        'Tách dụng cụ sống và chín, vệ sinh đúng lúc và bảo quản thức ăn sau khi nấu.',
        'https://www.who.int/activities/promoting-safe-food-handling/five-key-to-safer-food/',
        """
Mầm bệnh có thể chuyển từ thịt, cá sống sang thức ăn đã nấu qua tay, thớt, dao hoặc dịch chảy trong tủ lạnh. Cách sắp xếp công việc ngay từ đầu giúp giảm cơ hội lây nhiễm chéo trong bếp.

## Chuẩn bị riêng cho đồ sống và chín

Dùng riêng dao, thớt và đĩa cho thực phẩm sống với thức ăn đã nấu. Nếu phải dùng cùng dụng cụ, rửa sạch trước khi chuyển sang món khác. Cất thịt cá sống trong hộp hoặc túi kín và bố trí để nước từ chúng không chảy vào đồ ăn sẵn. Rửa tay bằng xà phòng sau khi xử lý thực phẩm sống.

## Nấu kỹ và bảo quản đúng lúc

Nấu chín kỹ, đặc biệt với thịt, gia cầm, trứng và hải sản. Đối với thức ăn còn lại, chia vào hộp nhỏ, sạch để dễ làm nguội rồi bảo quản lạnh sớm. WHO khuyên không để thức ăn đã nấu ở nhiệt độ phòng quá hai giờ. Khi hâm lại, làm nóng kỹ phần sẽ dùng.

## Giữ nước và nguyên liệu an toàn

Chọn nguyên liệu rõ nguồn gốc, còn hạn sử dụng và dùng nước an toàn khi nấu hoặc rửa rau quả. Dùng khăn sạch cho việc lau bề mặt tiếp xúc thực phẩm. Một bài tập đơn giản trong nhà là quy định trước đĩa nào dùng cho đồ sống, đĩa nào dành cho thức ăn đã chín.
"""),
    guide(
        'nha-va-xe-khong-khoi-thuoc', 'Tạo không gian không khói thuốc cho gia đình', 'Phòng bệnh',
        'Chuyển từ lời nhắc chung sang quy ước cụ thể cho nhà, xe và những lúc có khách.',
        'https://www.who.int/vietnam/vi/news/detail/27-09-2018-joint-campaign-promotes-respect-for-health-and-viet-nam-s-smoke-free-laws',
        """
Khói thuốc thụ động có thể ảnh hưởng đến người không hút, trong đó có trẻ em. Nhà và xe là hai nơi các thành viên thường ở gần nhau trong thời gian dài. Đặt quy ước rõ trước giúp việc nhắc nhở dễ thực hiện hơn khi có khách hoặc khi gia đình đi cùng xe.

## Áp dụng cho toàn bộ không gian trong nhà và xe

Thống nhất rằng các phòng, kể cả phòng có cửa sổ, và xe gia đình là khu vực không hút thuốc. Mở cửa, bật quạt hoặc chỉ hút ở một góc trong phòng không bảo vệ đầy đủ người khác khỏi khói. Nếu có người hút, thống nhất cách giữ khói không đi vào cửa, cửa sổ hoặc nơi trẻ đang chơi.

## Báo trước một cách cụ thể

Bạn có thể nói ngắn gọn khi mời khách: “Nhà mình giữ không gian trong nhà và xe không có khói thuốc.” Khi di chuyển cùng người khác, trao đổi trước khi lên xe thay vì chờ đến khi có khói. Dùng cùng một quy ước cho khách và người nhà để giảm hiểu lầm.

## Hỗ trợ nếu người hút muốn cai

Hỏi họ muốn được hỗ trợ cách nào, chẳng hạn nhắc lịch trao đổi với nhân viên y tế hoặc cùng thay đổi một thói quen hay gắn với việc hút. Mục đích là giảm phơi nhiễm cho cả nhà và hỗ trợ thay đổi theo cách người đó có thể duy trì.
"""),
    guide(
        'chuan-bi-va-theo-doi-lich-tiem', 'Ghi và theo dõi lịch tiêm chủng', 'Phòng bệnh',
        'Chuẩn bị lịch sử tiêm, câu hỏi và thông tin cần lưu sau buổi tiêm.',
        'https://www.who.int/vietnam/vi/news/feature-stories/detail/questions-and-answers-on-immunization',
        """
Tiêm chủng giúp cơ thể chuẩn bị đáp ứng với những bệnh có vắc xin phòng ngừa. Nhu cầu tiêm phụ thuộc vào tuổi, lịch sử đã tiêm và tình trạng sức khỏe. Một hồ sơ cập nhật giúp nơi tiêm xác định thông tin đã có và giải thích kế hoạch tiếp theo cho từng người.

## Tìm lại lịch sử tiêm trước buổi hẹn

Chuẩn bị sổ hoặc phiếu tiêm, ảnh chụp chứng nhận và thông tin về những mũi đã tiêm ở cơ sở khác. Nếu không nhớ, ghi rõ phần chưa chắc chắn và hỏi cơ sở có thể tra cứu bằng cách nào. Báo cho nhân viên y tế về phản ứng đáng chú ý sau mũi trước hoặc các vấn đề sức khỏe đang được theo dõi.

## Hỏi về mũi tiêm và kế hoạch tiếp theo

Hỏi vắc xin phòng bệnh gì, mũi này có vai trò gì trong lịch và còn mũi nào cần tiêm sau đó. Nếu đã lỡ hẹn, liên hệ nơi tiêm để hỏi lịch bù phù hợp. Nhờ hướng dẫn về việc theo dõi sau tiêm và cách liên hệ nếu có biểu hiện cần đánh giá.

## Cập nhật hồ sơ ngay sau buổi tiêm

Ghi ngày tiêm và tên vắc xin theo phiếu của cơ sở. Lưu phiếu ở một nơi dễ tìm, đặt nhắc lịch nếu có ngày hẹn tiếp theo và mang lại khi đi tiêm ở nơi khác. Với trẻ, chia sẻ lịch hẹn cho người chăm sóc sẽ đưa trẻ đi để tránh bỏ lỡ thông tin.
"""),
]
