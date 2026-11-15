# Tổng quan
Đây là project backend của một dự án nhỏ. 

Luồng hoạt động:
1. Khi user ấn nút "submit", sẽ truyền vào image và text vào backend
2. Backend gửi request gồm đầu vào trên cùng với prompt được mô tả trong section I. Generate target image trong /home/manhc/work/HAI/Drawing assitant.docx bằng OPENAI_API_KEY trong .env (có nghĩa là cần load các biến môi trường trong file .env)
3. Backend nhận phản hồi từ model, dự kiến sẽ nhận được 1 generated image từ model gọi là image A (báo lỗi nếu không nhận được đúng 1 ảnh)
4. Trường hợp 1: User ấn "re-generate" -> quay lại bước 1.
Trường hợp 2: User ấn "Accept" -> gửi image A cùng với prompt theo từng bước được mô tả trong section II. Generate instruction images trong /home/manhc/work/HAI/Drawing assitant.docx bằng OPENAI_API_KEY
5. Backend nhận phản hồi từ model, dự kiến sẽ nhận được 9 generated image từ model (báo lỗi nếu không nhận được đúng 9 ảnh)
6. Xếp các generated images này thành 1 queue theo thứ tự, mỗi khi nhận thông báo "Click" từ button "Next" trên màn hình thì chuyển qua ảnh tiếp theo trong queue.
7. Xây dựng các break point, phát hiện nếu có lỗi xảy ra.
8. Xây dựng 2 test cases để check hoạt động của model

# Nhiệm vụ cụ thể
Sử dụng môi trường hai:
$ conda activate hai
Hãy viết, tạo file và chạy thử nghiệm nhiệm vụ được mô tả như trên

# Giới hạn
Bạn chỉ có quyền đọc, ghi, tạo mới file trong folder HAI, không có quyền làm bất cứ gì ngoài folder này.

