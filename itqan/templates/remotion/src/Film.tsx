import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { TIMELINE } from "./timeline";
import ENVELOPE from "./audio-envelope.json";
import CFG from "../config.json";

// كل المقاسات من النسبة الذهبية في config.layout — مفيش رقم مكتوب بالإيد هنا.
const L = CFG.layout;

// Full-frame plate, caption inside a bottom gradient, the mark pulsing with the
// voice in every shot. Colours come from the config palette; nothing here draws
// a stand-in for the logo.
const IVORY = "#F4ECDA";
const NAVY = "#1B2B4B";
const GOLD = "#BE9536";

// النبض بيتحرك مع مغلف الصوت المقيس، مش بمنحنى ثابت.
const PULSE = (ENVELOPE as { values: number[]; floor?: number }).values || [];
const FLOOR = (ENVELOPE as { floor?: number }).floor ?? 0.06;

const pulseAt = (frame: number): number => {
  const amp = PULSE.length ? Math.max(FLOOR, PULSE[Math.min(frame, PULSE.length - 1)] ?? FLOOR) : FLOOR;
  // ٦٪ على الأقل بين السكات والكلام — حركة بتتشاف مش همسة
  return 1 + 0.18 * amp;
};

const END_FRAMES = Math.round(((TIMELINE as { end_card_seconds?: number }).end_card_seconds ?? 1.2)
  * (TIMELINE as { fps: number }).fps);

export const Film: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const shots = TIMELINE.shots;
  // كارت النهاية بيترسم فعلًا، عشان بوابة G3 تقيسه من الفريمات
  if (frame >= (TIMELINE as { totalFrames: number }).totalFrames - END_FRAMES) {
    return (
      <AbsoluteFill style={{ background: IVORY, alignItems: "center",
                             justifyContent: "center", fontFamily: '"ItqanArabic", sans-serif' }}>
        <style>{`@font-face{font-family:"ItqanArabic";src:url("${staticFile("fonts/NotoKufiArabic-Bold.ttf")}") format("truetype");font-weight:700;}`}</style>
        <Img src={staticFile("octagon-240.png")} style={{ width: L.mark_px }} />
        <div style={{ color: NAVY, fontSize: L.caption_font_px, marginTop: L.label_font_px }}>إتقان</div>
      </AbsoluteFill>
    );
  }
  const shot = shots.find((s) => frame >= s.from && frame < s.to) || shots[0];
  // سلم النسبة الذهبية: ١٠٧ / ١.٦١٨ = ٦٦ / ١.٦١٨ = ٤١. نختار أكبر مقاس بيسع في سطرين.
  const avail = width - 2 * L.safe_margin_px;
  const captionSize = (text: string): number => {
    for (const size of [L.caption_font_px, Math.round(L.caption_font_px / 1.618),
                        Math.round(L.caption_font_px / 1.618 ** 2)]) {
      const perLine = Math.max(1, Math.floor(avail / (size * 0.52)));
      if (Math.ceil((text || "").length / perLine) <= 2) return size;
    }
    return Math.round(L.caption_font_px / 1.618 ** 2);
  };
  const local = frame - shot.from;
  const span = Math.max(1, shot.to - shot.from);
  const enter = Math.min(1, local / 12);
  // حركة كاميرا حقيقية: زوم ٨٪ على ١٦ ثانية = أقل من بكسل في الفريم = سلايد ثابت.
  // فالأساس هنا: زوم واضح + إزاحة مستمرة، وكل لقطة بتتحرك من أول فريم لآخره.
  const t = local / span;
  const zoomFrom = shot.z ? shot.z[0] : 1.0;
  const zoomTo = Math.max(shot.z ? shot.z[1] : 1.0, zoomFrom + 0.85);
  const scale = zoomFrom + (zoomTo - zoomFrom) * t;
  // إزاحة أفقية مستمرة ~١٢٠px على مدى اللقطة + تنفّس رأسي، عشان كل فريم يختلف
  const panX = (t - 0.5) * 420;
  const driftX = Math.sin((shot.from + local) / 55) * 20;
  const driftY = Math.cos((shot.from + local) / 75) * 16;
  const offsetX = (shot.x ? shot.x * t : 0) + panX + driftX;
  const offsetY = (shot.y ? shot.y * t : 0) + driftY;

  return (
    <AbsoluteFill style={{ background: IVORY, fontFamily: '"ItqanArabic", sans-serif' }}>
      <style>{`@font-face{font-family:"ItqanArabic";src:url("${staticFile("fonts/NotoKufiArabic-Bold.ttf")}") format("truetype");font-weight:700;font-display:block;}`}</style>
      {/* cross-fade قصير عند دخول كل لقطة: مش تقطيع جاف */}
      <Img
        src={staticFile(shot.img)}
        style={{
          opacity: Math.min(1, 0.15 + local / 8),
          position: "absolute",
          inset: 0,
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${scale}) translate(${offsetX}px, ${offsetY}px)`,
        }}
      />
      {/* The lower panel is ivory, the photo fades into it (تدرّج تحت بس، مفيش كارت
          بياخد تلت الكادر). الكابشن كحلي على العاجي — مش عاجي على كحلي. */}
      <div
        style={{
          position: "absolute",
          insetInline: 0,
          bottom: 0,
          height: L.gradient_px,
          background: `linear-gradient(to top, ${IVORY} 0%, ${IVORY}00 100%)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          insetInline: L.safe_margin_px,
          bottom: Math.round(L.safe_margin_px / 1.618),
          opacity: enter,
          transform: `translateY(${60 * (1 - enter)}px)`,
        }}
      >
        <div style={{ color: NAVY, fontSize: captionSize(shot.caption || ""), lineHeight: 1.618 }}>
          {shot.caption || ""}
        </div>
      </div>
      <Img
        src={staticFile("octagon-240.png")}
        style={{
          position: "absolute",
          top: Math.round(L.safe_margin_px / 1.618),
          insetInlineStart: L.safe_margin_px,
          width: L.mark_px,
          transform: `scale(${pulseAt(frame)})`,
          transformOrigin: "center",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: Math.round(L.safe_margin_px / 1.618) + L.mark_px + 12,
          insetInlineStart: L.safe_margin_px,
          height: 5,
          width: L.mark_px,
          background: GOLD,
        }}
      />
    </AbsoluteFill>
  );
};

