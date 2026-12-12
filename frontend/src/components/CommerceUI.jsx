import { Link, NavLink, useLocation } from "react-router-dom";
import { useState } from "react";
import {
  PackageOpen,
  RefreshCw,
  UserRound,
  Package,
  CreditCard,
  ShieldCheck,
  CircuitBoard,
  MessageSquare,
  LayoutDashboard,
  Truck,
} from "lucide-react";
import { Loading, Notice } from "./UI";
import { statusNames } from "../lib/resources";
import { useApp } from "../lib/app-context";

export function Field({ label, id, children, ...props }) {
  return (
    <div className="form-field">
      <label htmlFor={id}>{label}</label>
      {children || <input id={id} {...props} />}
    </div>
  );
}
export function PhoneField({ label, id, value = "", onChange, required = false, ...props }) {
  const [touched, setTouched] = useState(false);
  const message = "Số điện thoại phải gồm đúng 10 chữ số (0–9).";
  const invalid = (required || value !== "") && !/^[0-9]{10}$/.test(value);
  const showError = invalid && (touched || value.length > 10 || /[^0-9]/.test(value));
  return (
    <div className="form-field">
      <label htmlFor={id}>{label}</label>
      <input
        {...props}
        id={id}
        type="tel"
        inputMode="numeric"
        autoComplete="tel"
        pattern="[0-9]{10}"
        required={required}
        value={value}
        aria-invalid={showError || undefined}
        aria-describedby={showError ? `${id}-error` : undefined}
        onChange={(event) => {
          event.target.setCustomValidity("");
          onChange(event);
        }}
        onBlur={() => setTouched(true)}
        onInvalid={(event) => {
          event.target.setCustomValidity(message);
          setTouched(true);
        }}
      />
      {showError && <small className="phone-field-error" id={`${id}-error`} role="alert">{message}</small>}
    </div>
  );
}
export function PageHeading({ title, description, children, back = "/" }) {
  const location = useLocation();
  const label =
    {
      "/dang-nhap": "Đăng nhập",
      "/dang-ky": "Đăng ký",
      "/linh-kien": "Linh kiện",
      "/build-pc": "Build PC với AI",
      "/pc-build-san": "PC build sẵn",
    }[location.pathname] || title;
  return (
    <div className="commerce-heading">
      <div className="breadcrumb">
        <Link to={back}>{back === "/" ? "Trang chủ" : "Quay lại"}</Link>
        <span>/</span>
        <span>{label}</span>
      </div>
      {title && (
        <div className="commerce-title">
          <div>
            <h1>{title}</h1>
            {description && <p>{description}</p>}
          </div>
          {children}
        </div>
      )}
    </div>
  );
}
export function ResourceState({
  resource,
  children,
  empty,
  emptyTitle = "Chưa có dữ liệu",
  emptyDescription,
  action,
}) {
  if (resource.loading) return <Loading />;
  if (resource.error)
    return (
      <Notice kind="error">
        {resource.error}
        <button className="text-button" onClick={resource.reload}>
          <RefreshCw size={15} />
          Thử lại
        </button>
      </Notice>
    );
  if (empty)
    return (
      <div className="commerce-empty">
        <PackageOpen size={42} strokeWidth={1.4} />
        <h2>{emptyTitle}</h2>
        <p>{emptyDescription}</p>
        {action}
      </div>
    );
  return children;
}
export function Status({ value, label }) {
  return (
    <span className={`status-label status-${value}`}>
      {label || statusNames[value] || value || "Chưa cập nhật"}
    </span>
  );
}
const accountLinks = [
  ["/tai-khoan", "Thông tin tài khoản", UserRound],
  ["/don-hang", "Đơn hàng của tôi", Package],
  ["/thanh-toan", "Lịch sử thanh toán", CreditCard],
  ["/bao-hanh", "Bảo hành", ShieldCheck],
  ["/cau-hinh-da-luu", "Cấu hình đã lưu", CircuitBoard],
  ["/lich-su-ai", "Lịch sử tư vấn AI", MessageSquare],
];
export function AccountLayout({ title, description, children }) {
  const { user } = useApp();
  const links = user?.role === "shipper"
    ? [accountLinks[0], ["/giao-hang", "Đơn giao của tôi", Truck], ...accountLinks.slice(1)]
    : accountLinks;
  return (
    <main className="container commerce-page account-page">
      <PageHeading title={title} description={description} />
      <div className="account-layout">
        <aside className="account-sidebar">
          <div className="account-identity">
            <span className="avatar">
              {user?.full_name?.slice(0, 1).toUpperCase()}
            </span>
            <strong>{user?.full_name}</strong>
            <small>{user?.email}</small>
          </div>
          <nav aria-label="Tài khoản">
            {links.map(([path, label, Icon]) => (
              <NavLink to={path} end key={path}>
                <Icon size={18} />
                {label}
              </NavLink>
            ))}
            {user?.role === "admin" && (
              <NavLink to="/quan-tri">
                <LayoutDashboard size={18} />
                Quản trị cửa hàng
              </NavLink>
            )}
          </nav>
        </aside>
        <div className="account-content">{children}</div>
      </div>
    </main>
  );
}
export function AddressFields({ value, onChange, required = true }) {
  const labels = {
    full_name: "Tên người nhận",
    phone_number: "Số điện thoại nhận hàng",
    address_line: "Số nhà, tên đường",
    ward: "Phường / xã",
    district: "Quận / huyện",
    province: "Tỉnh / thành phố",
  };
  return (
    <div className="form-grid">
      {Object.entries(labels).map(([key, label]) => (
        key === "phone_number" ? <PhoneField
          key={key}
          id={`address-${key}`}
          label={label}
          required={required}
          value={value[key] || ""}
          onChange={(e) => onChange({ ...value, [key]: e.target.value })}
        /> : <Field
          key={key}
          id={`address-${key}`}
          label={label}
          type="text"
          maxLength={key === "address_line" ? 500 : 150}
          autoComplete={
            {
              full_name: "name",
              address_line: "street-address",
              province: "address-level1",
              district: "address-level2",
              ward: "address-level3",
            }[key]
          }
          required={required}
          value={value[key] || ""}
          onChange={(e) => onChange({ ...value, [key]: e.target.value })}
        />
      ))}
    </div>
  );
}
