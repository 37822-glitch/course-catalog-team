import Link from "next/link";
export default function About() {
  return (
    <section className="panel stack narrow">
      <p className="eyebrow">About Forma</p>
      <h1>Learn by building.</h1>
      <p>
        Forma brings practical video courses in web development, design and AI
        into one catalog. Preview a lesson, enroll for free and mark each step
        as you finish.
      </p>
      <p>
        Your progress stays with your account. Save courses for later or ask the
        assistant to find a course that fits your goals.
      </p>
      <Link href="/courses" className="btn">
        Explore courses
      </Link>
    </section>
  );
}
