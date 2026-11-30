// Client-side render of the homepage. Crawlers that don't run JavaScript see an empty <div id="app">.
document.addEventListener("DOMContentLoaded", function () {
  document.getElementById("app").innerHTML =
    '<header><a href="/">Quillmoor Kettles</a> <nav><a href="/kettles/aurora">Aurora</a> <a href="/kettles/brook">Brook</a> <a href="/kettles/fjord">Fjord</a> <a href="/about">About</a> <a href="/faq">FAQ</a> <a href="/blog/how-to-descale">Blog</a></nav></header>' +
    "<main><h1>Hand-spun copper kettles from Leeds</h1>" +
    "<p>Quillmoor Kettles makes copper stovetop kettles by hand in a two-person workshop in Leeds, England. Every kettle is spun, tinned and tested in-house and ships with a 10-year warranty.</p>" +
    '<p><img src="/img/aurora.svg" alt="Aurora copper kettle on a stove"></p></main>';
});
