/** The band across the top of a page in the app: what it is, and its main action. */
export function PageHeader({
  title,
  description,
  children,
}: {
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <header className="flex min-h-21 shrink-0 flex-wrap items-center justify-between gap-3 border-b border-border bg-card px-5 py-4 md:px-8">
      <div>
        <h1 className="text-[22px] leading-tight font-bold tracking-tight">
          {title}
        </h1>
        {description ? (
          <p className="mt-0.5 text-sm text-muted-foreground">{description}</p>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {children}
      </div>
    </header>
  );
}
