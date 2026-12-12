import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useMutation } from "../lib/resources";
import { useApp } from "../lib/app-context";
import { Field } from "../components/CommerceUI";
import { Notice } from "../components/UI";
import AuthLayout from "../components/AuthLayout";

const stages = ["Email", "Xác minh OTP", "Mật khẩu mới"];
const MAX_OTP_ATTEMPTS = 2;
const remaining = (deadline, now) => Math.max(0, Math.ceil((deadline - now) / 1000));
const clock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

export default function PasswordRecovery() {
  const { logout } = useApp();
  const mutation = useMutation();
  const [step, setStep] = useState(0);
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [challenge, setChallenge] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [message, setMessage] = useState("");
  const [validation, setValidation] = useState("");
  const [failedAttempts, setFailedAttempts] = useState(0);
  const [retryAt, setRetryAt] = useState(0);
  const [expiresAt, setExpiresAt] = useState(0);
  const [now, setNow] = useState(Date.now);

  useEffect(() => {
    if (!retryAt && !expiresAt) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [retryAt, expiresAt]);

  const retrySeconds = remaining(retryAt, now);
  const expiresSeconds = remaining(expiresAt, now);
  const expired = step > 0 && step < 3 && expiresAt > 0 && expiresSeconds === 0;
  const attemptsExhausted = step === 1 && failedAttempts >= MAX_OTP_ATTEMPTS;

  async function sendCode() {
    setValidation("");
    const result = await mutation.run(async () => {
      try {
        return await api.post("/auth/forgot-password", { email: email.trim() });
      } catch (error) {
        if (error.response?.status === 429) {
          const seconds = Number(error.response.headers["retry-after"]) || 60;
          setRetryAt(Date.now() + seconds * 1000);
          setNow(Date.now());
        }
        throw error;
      }
    });
    if (result.ok) {
      const time = Date.now();
      setEmail(email.trim());
      setChallenge(result.data.challenge_id);
      setRetryAt(time + result.data.retry_after * 1000);
      setExpiresAt(time + result.data.expires_in * 1000);
      setNow(time);
      setFailedAttempts(0);
      setOtp(""); setResetToken(""); setPassword(""); setConfirm("");
      setMessage(result.data.message);
      setStep(1);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setValidation("");
    if (step === 0) return sendCode();
    if (attemptsExhausted) { setValidation("Bạn đã nhập sai OTP tối đa 2 lần. Vui lòng gửi lại mã OTP mới."); return; }
    if (expired) { setValidation("Phiên khôi phục đã hết hạn. Vui lòng gửi lại mã OTP."); return; }
    if (step === 1) {
      if (!/^[0-9]{6}$/.test(otp)) { setValidation("Vui lòng nhập đủ 6 chữ số OTP."); return; }
      const result = await mutation.run(() => api.post("/auth/verify-reset-otp", { email, challenge_id: challenge, otp }));
      if (result.ok) {
        const time = Date.now();
        setResetToken(result.data.reset_token);
        setChallenge(""); setOtp(""); setMessage(""); setFailedAttempts(0);
        setExpiresAt(time + result.data.expires_in * 1000);
        setNow(time); setStep(2);
      } else {
        const nextAttempts = failedAttempts + 1;
        setFailedAttempts(nextAttempts);
        if (nextAttempts >= MAX_OTP_ATTEMPTS) {
          setValidation("Bạn đã nhập sai OTP quá 2 lần. Mã OTP này đã bị hủy, vui lòng gửi lại mã mới.");
        }
      }
      return;
    }
    if (password !== confirm || new TextEncoder().encode(password).length > 72) {
      setValidation(password !== confirm ? "Mật khẩu nhập lại chưa khớp." : "Mật khẩu tối đa 72 byte UTF-8."); return;
    }
    const result = await mutation.run(() => api.post("/auth/reset-password", { token: resetToken, password, confirm_password: confirm }));
    if (result.ok) {
      setMessage(result.data.message);
      setPassword(""); setConfirm(""); setResetToken(""); setChallenge("");
      setFailedAttempts(0); setRetryAt(0); setExpiresAt(0); setStep(3);
      logout(true);
    }
  }

  function changeEmail() {
    setStep(0); setChallenge(""); setResetToken(""); setOtp("");
    setPassword(""); setConfirm(""); setFailedAttempts(0); setExpiresAt(0);
    setMessage(""); setValidation(""); mutation.clearError();
  }

  const title = ["Quên mật khẩu?", "Kiểm tra email của bạn", "Đặt mật khẩu mới", "Mật khẩu đã cập nhật"][step];
  const description = [
    "Nhập email đã đăng ký để nhận mã OTP gồm 6 chữ số.",
    "Nhập mã OTP trong email PCMaker để xác minh tài khoản.",
    "Email đã được xác minh. Chọn mật khẩu mới cho tài khoản của bạn.",
    "Bạn có thể đăng nhập PCMaker bằng mật khẩu mới.",
  ][step];

  return <AuthLayout><section className="auth password-recovery">
    <div className="section-kicker">TÀI KHOẢN PCMAKER</div>
    <h1>{title}</h1><p className="muted">{description}</p>
    {step < 3 && <ol className="recovery-progress" aria-label="Các bước khôi phục mật khẩu">
      {stages.map((label, index) => <li key={label} className={index <= step ? "is-active" : ""} aria-current={index === step ? "step" : undefined}>
        <span>{index + 1}</span><small>{label}</small>
      </li>)}
    </ol>}
    {step === 3 ? <><Notice>{message}</Notice><Link className="button button-primary full" to="/dang-nhap">Về đăng nhập</Link></> :
      <form className="stack-form" onSubmit={submit}>
        <fieldset disabled={mutation.busy}>
          {step === 0 ? <Field id="forgot-email" label="Email đăng ký" type="email" required autoComplete="email" maxLength={254} value={email} onChange={event => setEmail(event.target.value)} /> :
            <p className="recovery-email"><span>Email khôi phục</span><strong>{email}</strong></p>}
          {step === 1 && <>
            <Notice>{message}</Notice>
            <Field id="reset-otp" label="Mã OTP 6 số" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} minLength={6} required disabled={expired || attemptsExhausted} placeholder="000000" value={otp} aria-describedby="otp-help" onChange={event => setOtp(event.target.value.replace(/[^0-9]/g, "").slice(0, 6))} />
            <small id="otp-help">Mã dùng một lần, hiệu lực 60 giây, tối đa {MAX_OTP_ATTEMPTS} lần nhập sai (còn {Math.max(0, MAX_OTP_ATTEMPTS - failedAttempts)} lần thử). Kiểm tra cả thư rác nếu chưa thấy email.</small>
          </>}
          {step === 2 && <>
            <Field id="reset-password" label="Mật khẩu mới" type="password" autoComplete="new-password" required minLength={8} value={password} onChange={event => setPassword(event.target.value)} />
            <Field id="reset-confirm" label="Nhập lại mật khẩu" type="password" autoComplete="new-password" required minLength={8} value={confirm} onChange={event => setConfirm(event.target.value)} />
            <small>Từ 8 ký tự đến 72 byte UTF-8.</small>
          </>}
          {step > 0 && <p className={`recovery-expiry${expired || attemptsExhausted ? " is-expired" : ""}`} role="timer" aria-live="off">
            {attemptsExhausted ? "Đã hết lượt nhập OTP (sai 2 lần). Hãy gửi lại mã OTP mới." : expired ? "Đã hết hạn 60 giây. Hãy yêu cầu mã OTP mới." : `${step === 1 ? "Mã OTP" : "Phiên đặt mật khẩu"} còn hiệu lực ${clock(expiresSeconds)}`}
          </p>}
          {(validation || mutation.error) && <Notice kind="error">{validation || mutation.error}</Notice>}
          <button className="button button-primary full" disabled={expired || attemptsExhausted || (step === 0 && retrySeconds > 0)}>
            {mutation.busy ? "Đang xử lý…" : step === 0 ? (retrySeconds > 0 ? `Gửi mã sau ${retrySeconds}s` : "Gửi mã OTP") : step === 1 ? "Xác minh mã OTP" : "Lưu mật khẩu mới"}
          </button>
          {step > 0 && <div className="recovery-actions">
            <button type="button" className="text-link" onClick={sendCode} disabled={retrySeconds > 0}>{retrySeconds > 0 ? `Gửi lại sau ${retrySeconds}s` : "Gửi lại mã OTP"}</button>
            <button type="button" className="text-link" onClick={changeEmail}>Đổi email</button>
          </div>}
        </fieldset>
      </form>}
    <p className="small muted"><Link to="/dang-nhap" className="text-link">Quay lại đăng nhập</Link></p>
  </section></AuthLayout>;
}
