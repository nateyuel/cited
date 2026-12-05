export const THEME_KEY = "cited-theme";

// Runs in <head> before the first paint, so a night reader never sees a white flash.
export const THEME_SCRIPT = `(function(){var t;try{t=localStorage.getItem("${THEME_KEY}")}catch(e){}if(t!=="day"&&t!=="night")t=matchMedia("(prefers-color-scheme: dark)").matches?"night":"day";document.documentElement.dataset.theme=t})()`;
