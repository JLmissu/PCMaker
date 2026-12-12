import { Link } from "react-router-dom";
import { ArrowLeft, Cpu } from "lucide-react";
import { pcImage } from "../lib/figma";

const currentYear=new Date().getFullYear();

export default function AuthLayout({ children }) {
  return <main className="auth-page">
    <aside className="auth-story">
      <img src={pcImage} alt="Bộ máy PC với linh kiện và ánh sáng RGB" />
      <Link className="auth-brand" to="/"><Cpu size={28} /> PCMaker</Link>
      <div className="auth-story-copy"><span>YOUR BUILD. YOUR RULES.</span><h2>Cấu hình dành riêng<br />cho bạn.</h2><p>Chọn linh kiện, kiểm tra tương thích và lưu bộ PC bạn yêu thích.</p></div>
    </aside>
    <div className="auth-form-side">
      <Link to="/" className="text-link auth-back"><ArrowLeft size={16} /> Về cửa hàng</Link>
      <div className="auth-content">{children}</div>
      <small className="auth-copyright">© {currentYear} PCMaker</small>
    </div>
  </main>;
}
