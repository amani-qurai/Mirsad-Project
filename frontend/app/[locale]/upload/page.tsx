import { getTranslations, setRequestLocale } from "next-intl/server";
import { apiGet, requireUser } from "../../../src/api/server";
import type { Branch } from "../../../src/api/uploads";
import { UploadForm } from "../../../src/components/UploadForm";

export default async function UploadPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const user = await requireUser();
  const t = await getTranslations("upload");
  const errors = await getTranslations("errors");
  const branches = await apiGet<Branch[]>("/branches");
  return (
    <main className="page narrow-wide">
      <div className="page-head">
        <h1>{t("title")}</h1>
      </div>
      {user.role !== "resolver" ? (
        <p className="card">{errors("AUTH_FORBIDDEN")}</p>
      ) : (
        <UploadForm branches={branches.ok ? branches.data : []} />
      )}
    </main>
  );
}
