"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section role="alert" className="panel empty">
      <h1>We couldn’t load this page</h1>
      <p>The course service may be temporarily unavailable.</p>
      <button
        className="btn"
        onClick={() => {
          reset();
          location.reload();
        }}
      >
        Retry
      </button>
    </section>
  );
}
