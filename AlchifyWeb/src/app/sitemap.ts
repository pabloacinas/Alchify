import type { MetadataRoute } from "next";
export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/aviso-legal"].map(
    (path) => ({
      url: `https://www.alchify.co${path}`,
      changeFrequency: "monthly",
      priority: path ? 0.8 : 1,
    }),
  );
}
