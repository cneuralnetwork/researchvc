import { ProjectShell } from "@/components/shell/project-shell";
import { safeDecode } from "@/lib/entities";

export default async function ProjectLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ org: string; project: string }>;
}) {
  const { org, project } = await params;
  return (
    <ProjectShell org={safeDecode(org)} project={safeDecode(project)}>
      {children}
    </ProjectShell>
  );
}
