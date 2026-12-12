import { useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { api } from "../lib/api";
import { useApp } from "../lib/app-context";
import { safeNext, useMutation } from "../lib/resources";
import { Field, PhoneField } from "../components/CommerceUI";
import { Icon } from "../components/FigmaIcon";
import AuthLayout from "../components/AuthLayout";
import { Notice } from "../components/UI";

export default function Auth({ register = false }) {
  const { user, authReady, signIn, notify } = useApp();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const next = safeNext(params.get("next"));
  const [values, setValues] = useState({
    full_name: "",
    email: "",
    phone_number: "",
    password: "",
    confirm: "",
  });
  const [show, setShow] = useState(false);
  const [validation, setValidation] = useState("");
  const mutation = useMutation();
  function destination(role) {
    const defaultPath=role==="shipper" ? "/giao-hang" : role==="employee" ? "/quan-tri/don-hang" : role==="admin" ? "/quan-tri" : "/tai-khoan";
    if(!params.get("next"))return defaultPath;
    if(next.startsWith("/quan-tri") && !["admin","employee"].includes(role))return defaultPath;
    if(next.startsWith("/giao-hang") && role!=="shipper")return defaultPath;
    if(role==="employee" && next.startsWith("/quan-tri") && !["/quan-tri/don-hang","/quan-tri/dieu-phoi","/quan-tri/kho"].includes(next))return defaultPath;
    return next;
  }
  if (user && authReady) return <Navigate to={destination(user.role)} replace />;
  const change = (key) => (e) =>
    setValues({ ...values, [key]: e.target.value });
  async function submit(e) {
    e.preventDefault();
    setValidation("");
    if (
      register &&
      (values.password !== values.confirm ||
        new TextEncoder().encode(values.password).length > 72)
    ) {
      setValidation(
        values.password !== values.confirm
          ? "Mật khẩu nhập lại chưa khớp."
          : "Mật khẩu không được quá 72 byte UTF-8.",
      );
      return;
    }
    const body = register
      ? {
          full_name: values.full_name.trim(),
          email: values.email.trim(),
          password: values.password,
          phone_number: values.phone_number.trim() || null,
        }
      : { email: values.email.trim(), password: values.password };
    const response = await mutation.run(() =>
      api.post(register ? "/auth/register" : "/auth/login", body),
    );
    if (response.ok) {
      signIn(response.data);
      notify(register ? "Tạo tài khoản thành công." : "Đăng nhập thành công.");
      const role=response.data.user.role;
      navigate(destination(role), { replace: true });
    }
  }
  return (
    <AuthLayout>
      <section className="auth">
        <div className="section-kicker">CHÀO MỪNG ĐẾN PCMAKER</div>
        <h1>{register ? "Tạo tài khoản" : "Đăng nhập"}</h1>
        <p className="muted">Lưu cấu hình yêu thích, đồng hành cùng đam mê.</p>
        <form onSubmit={submit} className="stack-form">
          <fieldset disabled={mutation.busy}>
            {register && (
              <Field
                id="auth-name"
                label="Họ và tên"
                required
                maxLength={200}
                autoComplete="name"
                value={values.full_name}
                onChange={change("full_name")}
              />
            )}
            <Field
              id="auth-email"
              label="Email"
              type="email"
              placeholder="ban@example.com"
              required
              maxLength={254}
              autoComplete="username"
              value={values.email}
              onChange={change("email")}
            />
            {register && (
              <PhoneField
                id="auth-phone"
                label="Số điện thoại (tùy chọn)"
                type="tel"
                autoComplete="tel"
                value={values.phone_number}
                onChange={change("phone_number")}
              />
            )}
            <Field id="auth-password" label="Mật khẩu">
              <div className="password-field">
                <input
                  id="auth-password"
                  type={show ? "text" : "password"}
                  placeholder={
                    register ? "Tối thiểu 8 ký tự" : "Nhập mật khẩu của bạn"
                  }
                  required
                  minLength={register ? 8 : undefined}
                  autoComplete={register ? "new-password" : "current-password"}
                  value={values.password}
                  onChange={change("password")}
                />
                <button
                  type="button"
                  className="icon-button"
                  aria-label={show ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                  onClick={() => setShow(!show)}
                >
                  {show ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </Field>
            {register && (
              <>
                <small>Mật khẩu từ 8 ký tự, tối đa 72 byte UTF-8.</small>
                <Field
                  id="auth-confirm"
                  label="Nhập lại mật khẩu"
                  type={show ? "text" : "password"}
                  required
                  autoComplete="new-password"
                  value={values.confirm}
                  onChange={change("confirm")}
                />
              </>
            )}
            {(validation || mutation.error) && (
              <Notice kind="error">{validation || mutation.error}</Notice>
            )}
            {!register && <Link className="text-link forgot-link" to="/quen-mat-khau">Quên mật khẩu?</Link>}
            <button className="primary full" type="submit">
              {mutation.busy
                ? "Đang xử lý…"
                : register
                  ? "Tạo tài khoản"
                  : "Đăng nhập"}
              <Icon name="arrow" size={18} />
            </button>
          </fieldset>
        </form>
        <p className="small muted">
          {register ? "Đã có tài khoản?" : "Bạn chưa có tài khoản?"}{" "}
          <Link
            className="text-link"
            to={`${register ? "/dang-nhap" : "/dang-ky"}?next=${encodeURIComponent(next)}`}
          >
            {register ? "Đăng nhập" : "Đăng ký ngay"}
          </Link>
        </p>
        <span className="demo-label auth-data-label">
          Dữ liệu được xác thực bởi PCMaker
        </span>
      </section>
    </AuthLayout>
  );
}
