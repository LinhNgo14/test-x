# Shop Management System – Basic Requirements (For Code & Diagram Generation)

## 1. Purpose
Tài liệu này mô tả **yêu cầu cơ bản** của hệ thống Quản lý Cửa hàng nhằm làm **input cho việc sinh code, UML diagram (Use Case, Class, Sequence)** và thiết kế hệ thống.

---

## 2. System Overview
Hệ thống cho phép quản lý hoạt động bán hàng của một cửa hàng bán lẻ, bao gồm:
- Người dùng
- Sản phẩm
- Kho hàng
- Bán hàng
- Khách hàng
- Báo cáo

Hệ thống hoạt động theo mô hình client–server.

---

## 3. Actors

| Actor | Mô tả |
|------|------|
| Admin | Quản trị hệ thống, toàn quyền |
| Staff | Nhân viên bán hàng |
| Manager | Quản lý cửa hàng |

---

## 4. Functional Requirements

### FR-01 User Authentication
- Đăng nhập bằng username & password
- Đăng xuất khỏi hệ thống

### FR-02 User Management
- Tạo user
- Cập nhật user
- Xoá user
- Gán role cho user

### FR-03 Product Management
- Tạo sản phẩm
- Cập nhật sản phẩm
- Xoá sản phẩm
- Xem danh sách sản phẩm

**Product fields:**
- product_id
- name
- price
- cost
- quantity
- status

### FR-04 Category Management
- Tạo danh mục
- Gán sản phẩm vào danh mục

### FR-05 Inventory Management
- Nhập kho
- Xuất kho
- Cập nhật số lượng tồn

### FR-06 Order Management
- Tạo đơn hàng
- Thêm / xoá sản phẩm khỏi đơn
- Tính tổng tiền
- Áp dụng giảm giá

### FR-07 Payment
- Thanh toán tiền mặt
- Thanh toán chuyển khoản
- Lưu trạng thái thanh toán

### FR-08 Customer Management
- Tạo khách hàng
- Cập nhật khách hàng
- Xem lịch sử mua hàng

### FR-09 Report
- Báo cáo doanh thu theo thời gian
- Báo cáo tồn kho

---

## 5. Data Model (High-level)

### User
- user_id
- username
- password
- role

### Product
- product_id
- name
- price
- cost
- quantity
- category_id

### Category
- category_id
- name

### Order
- order_id
- user_id
- customer_id
- total_amount
- created_at

### OrderItem
- order_item_id
- order_id
- product_id
- quantity
- price

### Customer
- customer_id
- name
- phone

### Payment
- payment_id
- order_id
- method
- status

---

## 6. Business Rules
- Một Order phải có ít nhất 1 OrderItem
- Số lượng tồn kho không được âm
- Chỉ Admin mới được xoá User

---

## 7. Non-functional Requirements (Basic)
- Response time < 3s
- Authentication bằng JWT
- Log các thao tác quan trọng

---

## 8. Diagrams To Be Generated (Suggestion)
- Use Case Diagram
- Class Diagram
- Sequence Diagram: Create Order
- ER Diagram

---

## 9. Assumptions
- Một cửa hàng duy nhất
- Một đơn hàng thanh toán một lần

---

