import { useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { ArrowRight, Cpu, Layers3, Sparkles } from "lucide-react";
import { useApp } from "../lib/app-context";
import { designCategories, buildTag } from "../lib/figma";
import { currency } from "../lib/format";
import { useResource } from "../lib/resources";
import { ResourceState } from "./CommerceUI";
import { BuildPhoto } from "./BuildPhoto";
import { Icon } from "./FigmaIcon";

const sections = [
  { key: "products", name: "Linh kiện", path: "/linh-kien" },
  { key: "builds", name: "PC build sẵn", path: "/pc-build-san" },
  { key: "builder", name: "Build PC với AI", path: "/build-pc" },
];

function ComponentsMenu({ onNavigate }) {
  const { catalog } = useApp();
  return <>
    <div className="mega-heading"><div><strong>Tìm đúng linh kiện cho cấu hình của bạn.</strong><p>Khám phá theo nhóm và thương hiệu.</p></div><Link to="/linh-kien" onClick={onNavigate}>Tất cả linh kiện <ArrowRight size={16} /></Link></div>
    <div className="mega-categories">{designCategories.map(category => {
      const counts = new Map();
      for (const product of catalog.products) {
        if (product.category_slug === category.slug && product.brand) counts.set(product.brand, (counts.get(product.brand) || 0) + 1);
      }
      const brands = [...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a) || a.localeCompare(b, "vi")).slice(0, 4);
      const path = `/linh-kien?danh-muc=${category.slug}`;
      return <div className="mega-category" key={category.slug}>
        <Link className="mega-category-title" to={path} onClick={onNavigate}><Icon name={category.icon} size={28} /><span><strong>{category.name}</strong><small>{category.sub}</small></span></Link>
        <div className="mega-brands">{brands.map(brand => <Link key={brand} to={`${path}&thuong-hieu=${encodeURIComponent(brand)}`} onClick={onNavigate}>{brand}</Link>)}</div>
      </div>;
    })}</div>
  </>;
}

function BuildsMenu({ onNavigate, background }) {
  const resource = useResource("/prebuilts/");
  const builds = resource.data?.data || [];
  return <>
    <div className="mega-heading"><div><strong>Chọn bộ máy. Bắt đầu trải nghiệm.</strong><p>Cấu hình được chọn từ linh kiện tại PCMaker.</p></div><Link to="/pc-build-san" onClick={onNavigate}>Tất cả cấu hình <ArrowRight size={16} /></Link></div>
    <ResourceState resource={resource} empty={!builds.length} emptyTitle="Chưa có cấu hình build sẵn">
      <div className="mega-builds">{builds.slice(0, 4).map(build => <Link className="mega-build" key={build._id} to={`/pc-build-san/${build.slug}`} state={{ background }} onClick={onNavigate}>
        <div><BuildPhoto build={build} /></div><small>{buildTag(build.tag)}</small><strong>{build.name}</strong><span>{currency(build.total_price)} <ArrowRight size={15} /></span>
      </Link>)}</div>
    </ResourceState>
  </>;
}

function BuilderMenu({ onNavigate }) {
  return <div className="mega-builder">
    <div><Sparkles size={30} /><h2>Cấu hình hợp với bạn.</h2><p>Chọn ngân sách, chia sẻ nhu cầu. AI gợi ý bộ máy từ linh kiện hiện có.</p><Link className="primary" to="/build-pc" onClick={onNavigate}>Bắt đầu build PC <ArrowRight size={17} /></Link></div>
    <div className="mega-builder-links"><Link to="/linh-kien" onClick={onNavigate}><Cpu size={25} /><span><strong>Tự chọn linh kiện</strong><small>Đối chiếu thông số cho từng lựa chọn.</small></span><ArrowRight size={17} /></Link><Link to="/cau-hinh-da-luu" onClick={onNavigate}><Layers3 size={25} /><span><strong>Cấu hình đã lưu</strong><small>Tiếp tục với bộ PC bạn đang cân nhắc.</small></span><ArrowRight size={17} /></Link></div>
  </div>;
}

export function StorefrontNav({ mobile, onNavigate, children }) {
  const location = useLocation();
  const id = useId();
  const [expanded, setExpanded] = useState(null);
  const wrap = useRef(null), closeTimer = useRef(null), triggers = useRef({});
  const open = expanded?.locationKey === location.key && expanded.mobile === mobile ? expanded.key : null;
  const cancelClose = () => clearTimeout(closeTimer.current);
  const show = key => { cancelClose(); setExpanded({ key, locationKey: location.key, mobile }); };
  const close = () => { cancelClose(); setExpanded(null); };
  const leave = () => {
    cancelClose();
    if (!wrap.current?.contains(document.activeElement)) closeTimer.current = setTimeout(() => setExpanded(null), 180);
  };
  const follow = () => { close(); onNavigate(); };
  useEffect(() => {
    const outside = event => { if (!wrap.current?.contains(event.target)) setExpanded(null); };
    document.addEventListener("pointerdown", outside);
    return () => { document.removeEventListener("pointerdown", outside); clearTimeout(closeTimer.current); };
  }, []);
  function keyboard(event, key) {
    if (event.key === "ArrowDown") {
      event.preventDefault(); show(key);
      requestAnimationFrame(() => wrap.current?.querySelector(".mega-panel a")?.focus());
    }
  }
  return <nav ref={wrap} className={`storefront-nav${mobile ? " open" : ""}`} aria-label="Menu chính" onPointerEnter={cancelClose} onPointerLeave={event => { if (event.pointerType === "mouse") leave(); }} onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) close(); }} onKeyDown={event => {
    if (event.key === "Escape" && open) { event.stopPropagation(); close(); triggers.current[open]?.focus(); }
  }}>
    <Link className={`nav-home${location.pathname === "/" ? " active" : ""}`} to="/" aria-current={location.pathname === "/" ? "page" : undefined} onClick={follow} onFocus={close} onPointerEnter={close}>Trang chủ</Link>
    {sections.map(section => <div className={`nav-group${location.pathname.startsWith(section.path) ? " active" : ""}${open === section.key ? " expanded" : ""}`} key={section.key} onPointerEnter={event => { if (event.pointerType === "mouse") show(section.key); }}>
      <div className="nav-group-trigger"><Link ref={node => { triggers.current[section.key] = node; }} to={section.path} aria-current={location.pathname.startsWith(section.path) ? "page" : undefined} aria-expanded={open === section.key} aria-controls={`${id}-${section.key}`} onClick={event => {
        if (mobile) {
          event.preventDefault();
          if (open === section.key) close();
          else show(section.key);
        }
        else follow();
      }} onKeyDown={event => keyboard(event, section.key)}>{section.key === "builder" && <Sparkles size={15} />}{section.name}</Link></div>
      {open === section.key && <section className="mega-panel" id={`${id}-${section.key}`} aria-label={`Danh mục ${section.name}`}><div className="mega-inner">
        {section.key === "products" ? <ComponentsMenu onNavigate={follow} /> : section.key === "builds" ? <BuildsMenu onNavigate={follow} background={location} /> : <BuilderMenu onNavigate={follow} />}
      </div></section>}
    </div>)}
    {children}
  </nav>;
}
