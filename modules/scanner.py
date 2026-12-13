
import cv2
import numpy as np
from skimage.filters import threshold_local

from modules.logger import logger


class Scanner:

	def __init__(self, img: str) -> None:
		self.img = img
	
	def Scan_View(self) -> np.ndarray:
		logger.debug("Scanned View")
		# read the original image, copy it,
		# apply threshold to "scannify" it
		image = cv2.imread(self.img)
		orig = image.copy()
		
		# convert our image to grayscale, apply threshold
		# to create scanned view effect
		image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
		thr = threshold_local(image, 11, offset = 10, method = "gaussian")
		image = (image > thr).astype("uint8") * 255

		# show the original image and the edge detected image
		#cv2.imshow("orig", orig)
		#cv2.imshow("Scanned", image)
		#cv2.waitKey(0)
		#cv2.destroyAllWindows()
		logger.debug("Shapes: orig=%s, image=%s", np.shape(orig), np.shape(image))
    
		# Saving a B&W image itself
		cv2.imwrite('Part_scan_view.png', image)
		return image  # type: ignore[no-any-return]

if __name__=="__main__":
	# Defining the image name
	img = "tmp.jpeg"
	
	# Calling the scanner class
	scan = Scanner(img)
	
	# Scanning the image -> B&W scheme
	scanned_im = scan.Scan_View()        