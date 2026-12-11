function Footer() {
  return (
    <footer className="bg-[#85ced1] px-6 py-6 text-gray-800">
      <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 sm:flex-row">
        <p className="font-bold">E-Shop</p>
        <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-3">
          <a
            href="https://www.instagram.com/?hl=en"
            className="inline-flex items-center gap-2 font-medium hover:text-gray-700"
          >
            <svg aria-hidden="true" className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="3" width="18" height="18" rx="5" />
              <circle cx="12" cy="12" r="4" />
              <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
            </svg>
            Instagram
          </a>
          <a
            href="tel:02079460123"
            className="inline-flex items-center gap-2 font-medium hover:text-gray-700"
          >
            <svg aria-hidden="true" className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 3h4l2 5-2.5 2a15 15 0 0 0 5.5 5.5l2-2.5 5 2v4c0 1.1-.9 2-2 2C10 20 4 14 3 5c0-1.1.9-2 2-2Z" />
            </svg>
            020 7946 0123
          </a>
          <a
            href="mailto:admin@eshop.uk"
            className="inline-flex items-center gap-2 font-medium hover:text-gray-700"
          >
            <svg aria-hidden="true" className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="5" width="18" height="14" rx="2" />
              <path d="m3 7 9 6 9-6" />
            </svg>
            admin@eshop.uk
          </a>
        </div>
      </div>
    </footer>
  );
}

export default Footer;
