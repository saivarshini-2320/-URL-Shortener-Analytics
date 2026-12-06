// Copy generated short URL

function copyURL(url) {

    navigator.clipboard.writeText(url)
        .then(function () {

            alert("Short URL copied successfully!");

        })
        .catch(function () {

            alert("Unable to copy URL. Please copy it manually.");

        });

}