import { useState } from "react";
import { imageUrl } from "../lib/api";
import { productName } from "../lib/format";
import { Icon } from "./FigmaIcon";

export function BuildPhoto({ build, loading = "lazy" }) {
  const [failed, setFailed] = useState([]);
  const casePart = build.items?.find(part => part.category_slug === "case");
  const casePhotos = casePart?.images || [];
  const candidates = [...new Set([build.image_url, ...casePhotos].filter(Boolean))];
  const url = candidates.find(photo => !failed.includes(photo));
  const fromCase = casePhotos.includes(url);
  const fromAi = url === build.image_url && build.image_kind === "ai";
  const label = fromCase
    ? `${build.name}: ảnh vỏ máy ${productName(casePart)}`
    : `${build.name}: ${fromAi ? "ảnh AI minh họa PC đã lắp, chi tiết thực tế có thể khác" : "ảnh minh họa cấu hình"}`;

  return url ? <img
    className={`prebuilt-photo ${fromCase ? "prebuilt-case-photo" : fromAi ? "prebuilt-ai-photo" : ""}`}
    data-photo-kind={fromCase ? "case" : fromAi ? "ai" : "custom"}
    src={imageUrl(url)}
    alt={label}
    title={label}
    loading={loading}
    decoding="async"
    onError={() => setFailed(current => [...current, url])}
  /> : <div className="part-photo-empty prebuilt-photo-empty" role="img" aria-label={`Chưa có ảnh case của ${build.name}`}>
    <Icon name="case" size={40} />
    <span>Chưa có ảnh case</span>
  </div>;
}
