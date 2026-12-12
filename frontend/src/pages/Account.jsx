import { useState } from "react";
import { LoaderCircle, Save, KeyRound } from "lucide-react";
import { Reveal } from "../components/Motion";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { blankAddress, useMutation, useResource } from "../lib/resources";
import {
  AccountLayout,
  AddressFields,
  Field,
  PhoneField,
  ResourceState,
} from "../components/CommerceUI";
import { Notice } from "../components/UI";
import ShipperOverview from "../components/ShipperOverview";
function ProfileForm({ profile, onSaved }) {
  const { notify } = useApp();
  const [name, setName] = useState(profile.full_name);
  const [phone, setPhone] = useState(profile.phone_number || "");
  const [withAddress, setWithAddress] = useState(
    Boolean(profile.default_shipping_address),
  );
  const [addressError, setAddressError] = useState("");
  const [address, setAddress] = useState({
    ...blankAddress,
    ...profile.default_shipping_address,
  });
  const mutation = useMutation();
  async function submit(e) {
    e.preventDefault();
    setAddressError("");
    if (withAddress && Object.values(address).some(v => !String(v || "").trim())) {
      setAddressError("Điền đầy đủ địa chỉ nhận hàng trước khi lưu làm mặc định.");
      return;
    }
    const response = await mutation.run(async () => {
      await api.put("/users/profile", {
        full_name: name.trim(),
        phone_number: phone.trim() || null,
        default_shipping_address: withAddress ? address : null,
      });
      return api.get("/users/profile");
    });
    if (response.ok) {
      onSaved(response.data.data);
      notify("Đã cập nhật thông tin tài khoản.");
    }
  }
  return (
    <Reveal as="form" className="surface-panel stack-form profile-form" onSubmit={submit} aria-busy={mutation.busy}>
      <h2>Thông tin cá nhân</h2>
      <fieldset disabled={mutation.busy}>
        <div className="form-grid">
          <Field
            id="profile-name"
            label="Họ và tên"
            required
            maxLength={200}
            autoComplete="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Field
            id="profile-email"
            label="Email đăng nhập"
            type="email"
            value={profile.email}
            readOnly
          />
          <PhoneField
            id="profile-phone"
            label="Số điện thoại"
            type="tel"
            autoComplete="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
          />
        </div>
        <section className="profile-address">
        <h3>Địa chỉ nhận hàng</h3>
        <p className="muted">Điền địa chỉ tại đây; chọn lưu mặc định để tự điền khi đặt hàng.</p>
        <AddressFields value={address} onChange={(next)=>{setAddress(next);setWithAddress(Object.values(next).some(v=>String(v || "").trim()));}} required={withAddress} />
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={withAddress}
            onChange={(e) => setWithAddress(e.target.checked)}
          />
          Lưu địa chỉ nhận hàng mặc định
        </label>
        </section>
        {addressError && <Notice kind="error">{addressError}</Notice>}
        {mutation.error && <Notice kind="error">{mutation.error}</Notice>}
        <button className="button button-primary" disabled={mutation.busy}>
          {mutation.busy ? <LoaderCircle size={17} className="spin" aria-hidden="true" /> : <Save size={17} aria-hidden="true" />}
          {mutation.busy ? "Đang lưu thông tin…" : "Lưu thông tin"}
        </button>
      </fieldset>
    </Reveal>
  );
}
function PasswordForm() {
  const { logout, notify } = useApp();
  const [old, setOld] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [validation, setValidation] = useState("");
  const mutation = useMutation();
  async function submit(e) {
    e.preventDefault();
    setValidation("");
    if (
      password !== confirm ||
      new TextEncoder().encode(password).length > 72
    ) {
      setValidation(
        password !== confirm
          ? "Mật khẩu nhập lại chưa khớp."
          : "Mật khẩu không được quá 72 byte UTF-8.",
      );
      return;
    }
    const response = await mutation.run(() =>
      api.put("/users/change-password", {
        old_password: old,
        new_password: password,
      }),
    );
    if (response.ok) {
      logout();
      notify("Đã đổi mật khẩu. Đăng nhập lại bằng mật khẩu mới.");
    }
  }
  return (
    <Reveal as="form" className="surface-panel stack-form password-form" onSubmit={submit} delay={0.08} aria-busy={mutation.busy}>
      <h2>Đổi mật khẩu</h2>
      <fieldset disabled={mutation.busy}>
        <Field
          id="old-password"
          label="Mật khẩu hiện tại"
          type="password"
          autoComplete="current-password"
          required
          value={old}
          onChange={(e) => setOld(e.target.value)}
        />
        <div className="form-grid">
          <Field
            id="new-password"
            label="Mật khẩu mới"
            type="password"
            required
            minLength={8}
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <Field
            id="confirm-password"
            label="Nhập lại mật khẩu mới"
            type="password"
            required
            autoComplete="new-password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </div>
        {(validation || mutation.error) && (
          <Notice kind="error">{validation || mutation.error}</Notice>
        )}
        <button className="button button-outline" disabled={mutation.busy}>
          {mutation.busy ? <LoaderCircle size={17} className="spin" aria-hidden="true" /> : <KeyRound size={17} aria-hidden="true" />}
          {mutation.busy ? "Đang cập nhật…" : "Đổi mật khẩu"}
        </button>
      </fieldset>
    </Reveal>
  );
}
export default function Account() {
  const resource = useResource("/users/profile");
  const { user, updateUser } = useApp();
  return (
    <AccountLayout
      title="Tài khoản của bạn"
      description={user?.role === "shipper" ? "Quản lý thông tin cá nhân và các đơn giao được phân công." : "Quản lý thông tin và địa chỉ nhận hàng."}
    >
      {user?.role === "shipper" && <ShipperOverview />}
      <ResourceState resource={resource}>
        {resource.data?.data && (
          <ProfileForm
            profile={resource.data.data}
            onSaved={(profile) => {
              updateUser(profile);
              resource.reload();
            }}
          />
        )}
      </ResourceState>
      <PasswordForm />
    </AccountLayout>
  );
}
