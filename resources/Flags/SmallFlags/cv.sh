#!/bin/bash

#!/bin/bash
for f in *.svg; do
    name=${f%.*}.jpg
    echo $name
    convert "$f" "$name"
    magick "$name" -resize 20% "$name"
done

# convert "The Peoples Republic of the Congo.svg" -resize 20% "The_Peoples_Republic_Of_The_Congo.svg"
# magick "South Yemen.svg" -resize 20% South_Yemen.jpg

magick "Curacao & Sint Maarten.svg" -resize 20% "Curacao_&_Sint_Maarten.jpg"
magick "Croatia - German Puppet State.svg' -resize 20% "Croatia_-_German_Puppet_State.jpg"
