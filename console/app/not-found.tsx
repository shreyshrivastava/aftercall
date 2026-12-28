import { PageTitle, TextLink } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <PageTitle>Page not found</PageTitle>
      <p>
        This call or page does not exist. <TextLink href="/">Go to the overview</TextLink>
      </p>
    </>
  );
}
